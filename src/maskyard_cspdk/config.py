"""Set defaults before Maskyard reads its process-wide settings."""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HELPERS = ("geometry.py", "tech.py", "validation.py", "routing.py")
os.environ.setdefault("MASKYARD_LAYOUT_LAYER_PROPERTIES", str(ROOT / "layers.lyp"))
os.environ.setdefault(
    "MASKYARD_PCELL_DEPENDENCIES", json.dumps([str(ROOT / name) for name in HELPERS])
)
os.environ.setdefault("MASKYARD_SQLITE_BUSY_TIMEOUT_MS", "30000")
