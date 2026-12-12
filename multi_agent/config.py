"""Phase 5 settings. Every value is read from the environment at call time."""
import multi_agent  # noqa: F401  (puts the repo root and the Phase 1 backend on sys.path)
from agent.config import agent_model  # noqa: F401  (re-exported: the agents use the shared model setting)

LANGSMITH_PROJECT = "AI-Readiness-POC-01-P5"
DECISIONS = ("APPROVE", "REJECT", "REQUEST_MORE_INFO")
