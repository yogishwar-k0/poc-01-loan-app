"""Phase 4 settings. Every value is read from the environment at call time."""
import mcp_server  # noqa: F401  (puts the repo root and the Phase 1 backend on sys.path)
from agent.config import agent_model  # noqa: F401  (re-exported: the chat uses the same model setting)

LANGSMITH_PROJECT = "AI-Readiness-POC-01-P4"
HISTORY_TURNS = 4  # recent exchanges injected into each agent prompt
MAX_STORED_MESSAGES = 60  # per session, oldest dropped first
