"""Ensure impl/ is on sys.path so `alpha_engine` is importable."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
