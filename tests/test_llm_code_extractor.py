"""Tests for llm_code_extractor."""

from __future__ import annotations

import sys
from pathlib import Path

# Allow running directly against the ``src/`` layout without an install.
_SRC = Path(__file__).resolve().parent.parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from llm_code_extractor import (  # noqa: E402  (path set up above)
    CodeBlock,
    LLMCodeExtractor,
    extract_code_blocks,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PYTHON_BLOCK = "```python\nprint('hello')\n```"
YAML_BLOCK = "```yaml\nkey: value\n```"
UNLABELLED = "```\nsome code\n```"
MULTI = f"{PYTHON_BLOCK}\n\n{YAML_BLOCK}"


# ---------------------------------------------------------------------------
# CodeBlock dataclass
# ---------------------------------------------------------------------------


def test_codeblock_fields():
    b = CodeBlock(language="python", content="x = 1", index=0)
    assert b.language == "python"
    assert b.content == "x = 1"
    assert b.index == 0


def test_codeblock_matches_language_true():
    b = CodeBlock(language="Python", content="")
    assert b.matches_language("python") is True


def test_codeblock_matches_language_false():
    b = CodeBlock(language="python", content="")
    assert b.matches_language("yaml") is False


def test_codeblock_has_language_true():
    b = CodeBlock(language="python", content="")
    assert b.has_language() is True


def test_codeblock_has_language_false():
    b = CodeBlock(language="", content="")
    assert b.has_language() is False


def test_codeblock_line_count():
    b = CodeBlock(language="python", content="a\nb\nc")
    assert b.line_count() == 3


def test_codeblock_line_count_empty():
    b = CodeBlock(language="", content="")
    assert b.line_count() == 0


def test_codeblock_to_dict():
    b = CodeBlock(language="python", content="x=1", index=2, start=10, end=30)
    d = b.to_dict()
    assert d["language"] == "python"
    assert d["content"] == "x=1"
    assert d["index"] == 2
    assert d["start"] == 10
    assert d["end"] == 30


# ---------------------------------------------------------------------------
# extract_code_blocks — basic
# ---------------------------------------------------------------------------


def test_extract_single_python():
    blocks = extract_code_blocks(PYTHON_BLOCK)
    assert len(blocks) == 1
    assert blocks[0].language == "python"
    assert blocks[0].content == "print('hello')"


def test_extract_yaml():
    blocks = extract_code_blocks(YAML_BLOCK)
    assert blocks[0].language == "yaml"
    assert blocks[0].content == "key: value"


def test_extract_unlabelled():
    blocks = extract_code_blocks(UNLABELLED)
    assert len(blocks) == 1
    assert blocks[0].language == ""
    assert blocks[0].content == "some code"


def test_extract_multiple():
    blocks = extract_code_blocks(MULTI)
    assert len(blocks) == 2
    assert blocks[0].language == "python"
    assert blocks[1].language == "yaml"


def test_extract_empty_text():
    assert extract_code_blocks("") == []


def test_extract_no_blocks():
    assert extract_code_blocks("plain prose no code here") == []


def test_extract_index_set():
    blocks = extract_code_blocks(MULTI)
    assert blocks[0].index == 0
    assert blocks[1].index == 1


def test_extract_start_end_set():
    blocks = extract_code_blocks(PYTHON_BLOCK)
    assert blocks[0].start == 0
    assert blocks[0].end > 0


def test_extract_trailing_newline_stripped():
    text = "```python\ncode\n\n```"
    blocks = extract_code_blocks(text)
    assert not blocks[0].content.endswith("\n")


# ---------------------------------------------------------------------------
# extract_code_blocks — language filter
# ---------------------------------------------------------------------------


def test_filter_by_language():
    blocks = extract_code_blocks(MULTI, language="python")
    assert len(blocks) == 1
    assert blocks[0].language == "python"


def test_filter_by_language_case_insensitive():
    blocks = extract_code_blocks(PYTHON_BLOCK, language="PYTHON")
    assert len(blocks) == 1


def test_filter_no_match():
    assert extract_code_blocks(PYTHON_BLOCK, language="yaml") == []


def test_filter_unlabelled():
    text = f"{UNLABELLED}\n\n{PYTHON_BLOCK}"
    blocks = extract_code_blocks(text, language="")
    assert len(blocks) == 1
    assert blocks[0].language == ""


def test_filter_reindexes():
    text = f"{PYTHON_BLOCK}\n\n{YAML_BLOCK}\n\n{PYTHON_BLOCK}"
    blocks = extract_code_blocks(text, language="python")
    assert [b.index for b in blocks] == [0, 1]


# ---------------------------------------------------------------------------
# LLMCodeExtractor
# ---------------------------------------------------------------------------


def test_extractor_extract_all():
    e = LLMCodeExtractor()
    blocks = e.extract(MULTI)
    assert len(blocks) == 2


def test_extractor_default_language():
    e = LLMCodeExtractor(language="python")
    blocks = e.extract(MULTI)
    assert all(b.language == "python" for b in blocks)


def test_extractor_per_call_override():
    e = LLMCodeExtractor(language="python")
    blocks = e.extract(MULTI, language="yaml")
    assert blocks[0].language == "yaml"


def test_extractor_first():
    e = LLMCodeExtractor()
    block = e.first(MULTI)
    assert block is not None
    assert block.language == "python"


def test_extractor_first_none():
    e = LLMCodeExtractor()
    assert e.first("no code here") is None


def test_extractor_first_content():
    e = LLMCodeExtractor()
    assert e.first_content(PYTHON_BLOCK) == "print('hello')"


def test_extractor_first_content_none():
    e = LLMCodeExtractor()
    assert e.first_content("no code") is None


def test_extractor_count():
    e = LLMCodeExtractor()
    assert e.count(MULTI) == 2


def test_extractor_count_filtered():
    e = LLMCodeExtractor()
    assert e.count(MULTI, language="python") == 1


def test_extractor_languages():
    e = LLMCodeExtractor()
    langs = e.languages(MULTI)
    assert langs == ["python", "yaml"]


def test_extractor_has_language_true():
    e = LLMCodeExtractor()
    assert e.has_language(MULTI, "python") is True


def test_extractor_has_language_false():
    e = LLMCodeExtractor()
    assert e.has_language(MULTI, "rust") is False


def test_extractor_repr():
    r = repr(LLMCodeExtractor(language="python"))
    assert "python" in r


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


def test_multiline_content():
    text = "```python\ndef foo():\n    return 1\n```"
    blocks = extract_code_blocks(text)
    assert "def foo():" in blocks[0].content
    assert "    return 1" in blocks[0].content


def test_language_with_spaces():
    text = "```  python  \ncode\n```"
    blocks = extract_code_blocks(text)
    assert blocks[0].language == "python"


def test_empty_block():
    text = "```python\n```"
    blocks = extract_code_blocks(text)
    assert len(blocks) == 1
    assert blocks[0].content == ""
