"""Run the command line with ``python -m chunkvet``."""

from __future__ import annotations

import sys

from chunkvet.cli import main

if __name__ == "__main__":
    sys.exit(main())
