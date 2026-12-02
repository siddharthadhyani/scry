"""Make ``src/`` importable for the suite without installing the package.

``python -m unittest discover -s tests`` puts this directory on ``sys.path``,
so every test module starts with ``import _path``.
"""

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
