"""Extract fenced code blocks from LLM text output.

Parses triple-backtick fenced blocks with optional language tags.
Returns structured :class:`CodeBlock` objects with language, content,
and position metadata.

Example::

    from llm_code_extractor import extract_code_blocks

    text = '''
    Here is the solution:

    ```python
    def add(a, b):
        return a + b
    ```

    And a config snippet:

    ```yaml
    key: value
    ```
    '''

    blocks = extract_code_blocks(text)
    # blocks[0].language == "python"
    # blocks[0].content  == "def add(a, b):\\n    return a + b"
    # blocks[1].language == "yaml"
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

# Match triple-backtick fenced blocks with optional language tag.
# Group 1 = language (may be empty string), Group 2 = content.
_FENCE_RE = re.compile(
    r"```([^\n`]*)\n(.*?)```",
    re.DOTALL,
)


@dataclass
class CodeBlock:
    """A single fenced code block extracted from LLM output.

    Attributes:
        language: The language tag (e.g. ``"python"``) or empty string.
        content:  The raw block content, trailing newline stripped.
        index:    0-based position in the list of extracted blocks.
        start:    Character offset where the fence opens in the source.
        end:      Character offset where the fence closes.
    """

    language: str
    content: str
    index: int = 0
    start: int = 0
    end: int = 0

    def matches_language(self, lang: str) -> bool:
        """Return ``True`` if the language tag matches *lang* (case-insensitive)."""
        return self.language.lower() == lang.lower()

    def has_language(self) -> bool:
        """Return ``True`` if a non-empty language tag is present."""
        return bool(self.language.strip())

    def line_count(self) -> int:
        """Number of lines in *content* (0 for empty)."""
        if not self.content:
            return 0
        return len(self.content.splitlines())

    def to_dict(self) -> dict[str, Any]:
        """Return a plain dict representation."""
        return {
            "index": self.index,
            "language": self.language,
            "content": self.content,
            "start": self.start,
            "end": self.end,
            "line_count": self.line_count(),
        }


def extract_code_blocks(
    text: str,
    *,
    language: str | None = None,
) -> list[CodeBlock]:
    """Extract all fenced code blocks from *text*.

    Args:
        text:     Source text to scan.
        language: When given, return only blocks whose language tag
                  matches (case-insensitive).  ``""`` matches unlabelled
                  blocks only.

    Returns:
        List of :class:`CodeBlock` objects in source order (empty if none).

    Carriage returns from Windows (``\\r\\n``) or classic Mac (``\\r``) line
    endings are normalised to ``\\n`` before parsing, so extracted content
    never contains stray ``\\r`` characters regardless of the input source.
    """
    # Normalise line endings so CRLF / CR input does not leak carriage
    # returns into the language tag or block content.
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")

    blocks: list[CodeBlock] = []
    for i, match in enumerate(_FENCE_RE.finditer(text)):
        lang = match.group(1).strip()
        content = match.group(2).rstrip("\n")
        block = CodeBlock(
            language=lang,
            content=content,
            index=i,
            start=match.start(),
            end=match.end(),
        )
        blocks.append(block)

    if language is not None:
        blocks = [b for b in blocks if b.language.lower() == language.lower()]
        # Re-index after filter
        for new_i, b in enumerate(blocks):
            b.index = new_i

    return blocks


class LLMCodeExtractor:
    """Stateful code-block extractor with convenience methods.

    Args:
        language: Optional default language filter applied to all
                  :meth:`extract` calls (can be overridden per call).
    """

    def __init__(self, language: str | None = None) -> None:
        self._default_language = language

    def extract(
        self,
        text: str,
        *,
        language: str | None = None,
    ) -> list[CodeBlock]:
        """Extract code blocks from *text*.

        Uses *language* if given, otherwise falls back to the constructor
        default. If neither is set all blocks are returned.
        """
        lang = language if language is not None else self._default_language
        return extract_code_blocks(text, language=lang)

    def first(
        self,
        text: str,
        *,
        language: str | None = None,
    ) -> CodeBlock | None:
        """Return the first code block, or ``None`` if none found."""
        blocks = self.extract(text, language=language)
        return blocks[0] if blocks else None

    def first_content(
        self,
        text: str,
        *,
        language: str | None = None,
    ) -> str | None:
        """Return the content of the first block, or ``None``."""
        block = self.first(text, language=language)
        return block.content if block else None

    def count(self, text: str, *, language: str | None = None) -> int:
        """Return the number of code blocks in *text*."""
        return len(self.extract(text, language=language))

    def languages(self, text: str) -> list[str]:
        """Return sorted list of distinct language tags found in *text*."""
        return sorted({b.language for b in extract_code_blocks(text)})

    def has_language(self, text: str, language: str) -> bool:
        """Return ``True`` if at least one block with *language* exists."""
        return self.count(text, language=language) > 0

    def __repr__(self) -> str:
        return f"LLMCodeExtractor(language={self._default_language!r})"
