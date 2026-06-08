"""Standard-library ``unittest`` suite for :mod:`llm_code_extractor`.

This mirrors the pytest suite in :mod:`test_llm_code_extractor` but uses only
the Python standard library, so it can be run with no third-party
dependencies::

    python3 -m unittest discover -s tests

It also covers regressions that the original suite missed: CRLF/CR line-ending
normalisation and the removal of the broken ``CodeBlock.is_language`` property.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

# Make the ``src/`` layout importable when running without an editable install
# (e.g. ``python3 -m unittest discover -s tests``). No-op once installed.
_SRC = Path(__file__).resolve().parent.parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from llm_code_extractor import (  # noqa: E402  (path set up above)
    CodeBlock,
    LLMCodeExtractor,
    extract_code_blocks,
)

PYTHON_BLOCK = "```python\nprint('hello')\n```"
YAML_BLOCK = "```yaml\nkey: value\n```"
UNLABELLED = "```\nsome code\n```"
MULTI = f"{PYTHON_BLOCK}\n\n{YAML_BLOCK}"


class CodeBlockTests(unittest.TestCase):
    def test_fields(self) -> None:
        b = CodeBlock(language="python", content="x = 1", index=0)
        self.assertEqual(b.language, "python")
        self.assertEqual(b.content, "x = 1")
        self.assertEqual(b.index, 0)

    def test_matches_language_case_insensitive(self) -> None:
        self.assertTrue(CodeBlock("Python", "").matches_language("python"))
        self.assertFalse(CodeBlock("python", "").matches_language("yaml"))

    def test_has_language(self) -> None:
        self.assertTrue(CodeBlock("python", "").has_language())
        self.assertFalse(CodeBlock("", "").has_language())
        self.assertFalse(CodeBlock("   ", "").has_language())

    def test_line_count(self) -> None:
        self.assertEqual(CodeBlock("python", "a\nb\nc").line_count(), 3)
        self.assertEqual(CodeBlock("", "").line_count(), 0)

    def test_to_dict(self) -> None:
        d = CodeBlock("python", "x=1", index=2, start=10, end=30).to_dict()
        self.assertEqual(d["language"], "python")
        self.assertEqual(d["content"], "x=1")
        self.assertEqual(d["index"], 2)
        self.assertEqual(d["start"], 10)
        self.assertEqual(d["end"], 30)
        self.assertEqual(d["line_count"], 1)

    def test_is_language_property_removed(self) -> None:
        # The original placeholder property was broken and misleading.
        self.assertFalse(hasattr(CodeBlock("python", ""), "is_language"))


class ExtractTests(unittest.TestCase):
    def test_single_python(self) -> None:
        blocks = extract_code_blocks(PYTHON_BLOCK)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].language, "python")
        self.assertEqual(blocks[0].content, "print('hello')")

    def test_unlabelled(self) -> None:
        blocks = extract_code_blocks(UNLABELLED)
        self.assertEqual(blocks[0].language, "")
        self.assertEqual(blocks[0].content, "some code")

    def test_multiple_and_index(self) -> None:
        blocks = extract_code_blocks(MULTI)
        self.assertEqual([b.language for b in blocks], ["python", "yaml"])
        self.assertEqual([b.index for b in blocks], [0, 1])

    def test_empty_and_no_blocks(self) -> None:
        self.assertEqual(extract_code_blocks(""), [])
        self.assertEqual(extract_code_blocks("plain prose"), [])

    def test_start_end_offsets(self) -> None:
        b = extract_code_blocks(PYTHON_BLOCK)[0]
        self.assertEqual(b.start, 0)
        self.assertGreater(b.end, 0)

    def test_trailing_newline_stripped(self) -> None:
        blocks = extract_code_blocks("```python\ncode\n\n```")
        self.assertFalse(blocks[0].content.endswith("\n"))

    def test_language_with_surrounding_spaces(self) -> None:
        blocks = extract_code_blocks("```  python  \ncode\n```")
        self.assertEqual(blocks[0].language, "python")

    def test_empty_block(self) -> None:
        blocks = extract_code_blocks("```python\n```")
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].content, "")


class LineEndingTests(unittest.TestCase):
    """Regression tests: carriage returns must not leak into output."""

    def test_crlf_content_normalised(self) -> None:
        text = "```python\r\ndef f():\r\n    return 1\r\n```"
        block = extract_code_blocks(text)[0]
        self.assertEqual(block.language, "python")
        self.assertEqual(block.content, "def f():\n    return 1")
        self.assertNotIn("\r", block.content)

    def test_crlf_language_tag_normalised(self) -> None:
        block = extract_code_blocks("```python\r\ncode\r\n```")[0]
        self.assertEqual(block.language, "python")
        self.assertNotIn("\r", block.language)

    def test_cr_only_normalised(self) -> None:
        block = extract_code_blocks("```python\rprint(1)\r```")[0]
        self.assertEqual(block.content, "print(1)")
        self.assertNotIn("\r", block.content)

    def test_lf_behaviour_unchanged(self) -> None:
        block = extract_code_blocks("```python\nprint(1)\n```")[0]
        self.assertEqual(block.content, "print(1)")


class FilterTests(unittest.TestCase):
    def test_filter_by_language(self) -> None:
        blocks = extract_code_blocks(MULTI, language="python")
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].language, "python")

    def test_filter_case_insensitive(self) -> None:
        self.assertEqual(len(extract_code_blocks(PYTHON_BLOCK, language="PYTHON")), 1)

    def test_filter_no_match(self) -> None:
        self.assertEqual(extract_code_blocks(PYTHON_BLOCK, language="yaml"), [])

    def test_filter_unlabelled(self) -> None:
        text = f"{UNLABELLED}\n\n{PYTHON_BLOCK}"
        blocks = extract_code_blocks(text, language="")
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].language, "")

    def test_filter_reindexes(self) -> None:
        text = f"{PYTHON_BLOCK}\n\n{YAML_BLOCK}\n\n{PYTHON_BLOCK}"
        blocks = extract_code_blocks(text, language="python")
        self.assertEqual([b.index for b in blocks], [0, 1])


class ExtractorTests(unittest.TestCase):
    def test_extract_all(self) -> None:
        self.assertEqual(len(LLMCodeExtractor().extract(MULTI)), 2)

    def test_default_language(self) -> None:
        e = LLMCodeExtractor(language="python")
        self.assertTrue(all(b.language == "python" for b in e.extract(MULTI)))

    def test_per_call_override(self) -> None:
        e = LLMCodeExtractor(language="python")
        self.assertEqual(e.extract(MULTI, language="yaml")[0].language, "yaml")

    def test_first_and_first_none(self) -> None:
        e = LLMCodeExtractor()
        first = e.first(MULTI)
        self.assertIsNotNone(first)
        assert first is not None  # narrow type for static checkers
        self.assertEqual(first.language, "python")
        self.assertIsNone(e.first("no code here"))

    def test_first_content(self) -> None:
        e = LLMCodeExtractor()
        self.assertEqual(e.first_content(PYTHON_BLOCK), "print('hello')")
        self.assertIsNone(e.first_content("no code"))

    def test_count(self) -> None:
        e = LLMCodeExtractor()
        self.assertEqual(e.count(MULTI), 2)
        self.assertEqual(e.count(MULTI, language="python"), 1)

    def test_languages(self) -> None:
        self.assertEqual(LLMCodeExtractor().languages(MULTI), ["python", "yaml"])

    def test_has_language(self) -> None:
        e = LLMCodeExtractor()
        self.assertTrue(e.has_language(MULTI, "python"))
        self.assertFalse(e.has_language(MULTI, "rust"))

    def test_repr(self) -> None:
        self.assertIn("python", repr(LLMCodeExtractor(language="python")))


if __name__ == "__main__":
    unittest.main()
