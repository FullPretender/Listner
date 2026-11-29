#!/usr/bin/env python3
"""Listner launcher for a source checkout: run with the project's virtualenv python."""

import sys

from listner.cli import run

if __name__ == "__main__":
    sys.exit(run())
