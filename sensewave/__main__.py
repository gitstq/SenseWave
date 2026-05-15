"""
SenseWave - Package Entry Point
Allows running the package as a module: python -m sensewave
"""

import sys

from .cli import main


def run() -> None:
    """Entry point for python -m sensewave."""
    sys.exit(main())


if __name__ == "__main__":
    run()
