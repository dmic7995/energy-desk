"""Make the repository root importable so tests can use `import pipeline...` when run as `pytest pipeline/tests/`."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
