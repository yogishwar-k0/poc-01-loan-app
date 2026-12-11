"""Phase 2: RAG pipeline over the LAMS user manual.

Makes the Phase 1 backend package (`app`) importable so the shared structlog / OpenTelemetry
setup is reused, however the entry points are launched.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT, ROOT / "backend"):
    if str(_path) not in sys.path:
        sys.path.append(str(_path))
