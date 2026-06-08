"""Test package bootstrap.

Adds the ``src/`` directory to ``sys.path`` so the package can be imported
when the tests are run without an editable install, e.g.::

    python3 -m unittest discover -s tests

When the package is installed (``pip install -e .``) this is a harmless no-op.
"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent.parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
