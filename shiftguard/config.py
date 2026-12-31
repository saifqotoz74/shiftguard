from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("SHIFTGUARD_DATA", ROOT / "data"))
DB_PATH = Path(os.environ.get("SHIFTGUARD_DB", DATA / "shiftguard.db"))
WEB = Path(__file__).resolve().parent / "web"
