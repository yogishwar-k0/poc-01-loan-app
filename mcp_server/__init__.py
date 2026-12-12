"""Phase 4: FastMCP server and LangChain adapters over the Phase 1 loan API.

Importing this package makes the repo root (for `agent`, `rag`, `ui_kit`) and the Phase 1 backend
(`app`) importable, however the entry points are launched.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT, ROOT / "backend"):
    if str(_path) not in sys.path:
        sys.path.append(str(_path))
