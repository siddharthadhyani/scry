"""Allow ``python -m scry`` when the package is importable but not installed."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
