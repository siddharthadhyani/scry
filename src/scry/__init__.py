"""scry — offline recon and triage toolkit for authorized security testing.

The package never performs network I/O. Each module takes text or a path that
the caller already holds and returns plain Python data structures, so results
can be embedded in reports, snapshotted, or diffed later.
"""

__version__ = "0.1.0"
__all__ = ["__version__"]
