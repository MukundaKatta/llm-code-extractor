# llm-code-extractor

Extract fenced code blocks from LLM text output.

```python
from llm_code_extractor import extract_code_blocks, LLMCodeExtractor

text = """
Here is the solution:

```python
def add(a, b):
    return a + b
```

And a config:

```yaml
key: value
```
"""

blocks = extract_code_blocks(text)
# blocks[0].language == "python"
# blocks[0].content  == "def add(a, b):\n    return a + b"

# Filter by language
python = extract_code_blocks(text, language="python")

# Class API
extractor = LLMCodeExtractor()
first = extractor.first(text)              # CodeBlock | None
code  = extractor.first_content(text, language="python")  # str | None
print(extractor.languages(text))           # ["python", "yaml"]
print(extractor.count(text))               # 2
```

## Install

```bash
pip install llm-code-extractor
```

## Features

- Extracts all triple-backtick fenced blocks
- Optional language tag (e.g. ` ```python `) parsed and accessible
- `language=` filter for `extract_code_blocks` and extractor methods
- Case-insensitive language matching
- `CodeBlock` dataclass with content, language, index, start, end
- `LLMCodeExtractor` class with default language and `first_content()` shortcut
- Normalises `\r\n` / `\r` line endings, so extracted content never carries stray carriage returns
- Fully type-hinted and ships a `py.typed` marker for downstream type checkers
- Zero runtime dependencies

## API

```python
# Module-level
extract_code_blocks(text, *, language=None)   -> list[CodeBlock]

# CodeBlock
block.language        -> str
block.content         -> str
block.index           -> int
block.start / .end    -> int  # char offsets in source
block.has_language()  -> bool
block.matches_language(lang)  -> bool
block.line_count()    -> int
block.to_dict()       -> dict

# LLMCodeExtractor
e = LLMCodeExtractor(language=None)
e.extract(text, *, language=None)         -> list[CodeBlock]
e.first(text, *, language=None)           -> CodeBlock | None
e.first_content(text, *, language=None)   -> str | None
e.count(text, *, language=None)           -> int
e.languages(text)                         -> list[str]
e.has_language(text, language)            -> bool
```

## Development

Run the test suite. The project ships both a pytest suite and a
standard-library `unittest` suite, so the tests can be run with no
third-party dependencies:

```bash
# Standard library only — no install required
python3 -m unittest discover -s tests -t .

# Or, with the dev extras installed (pip install -e ".[dev]")
pytest -q
ruff check src tests
```

## License

MIT
