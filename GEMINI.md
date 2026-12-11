# GEMINI.md — Google Antigravity Workspace Instructions

@AGENTS.md

## Antigravity Session Protocol (Two-Laptop Windows Workflow)
- **Canonical Self-Contained Blueprint:** **Always read `AGENTS.md` in full at the start of every session.** It contains the complete, self-contained specification for Phases 1–5, schemas, routes, RAG corpus, MCP/LangGraph contracts, observability rules, and all 110 test cases.
- **Do NOT stage raw `specs/` or `results/` files** — both are gitignored by design.
- Enforce Python **3.11–3.14 only** (never 3.15+), zero hardcoded machine paths, dynamic `os.getenv(...)` lookups at call time, `capsys`-safe OpenTelemetry `ConsoleSpanExporter` + `structlog` JSON logging + LangSmith (`AI-Readiness-POC-01-P2`..`P5`), and mandatory `pytest --junitxml=results/phase{N}-results.xml` verification before advancing phases.
- **Handoff Rule:** Always update **Section 11 (Current Handoff Status & Next Step)** in `AGENTS.md` before committing to `main`.
- **UI Rule:** Every UI (React or Streamlit, Phases 1–5) follows the **Section 12 design language** in `AGENTS.md`. Streamlit apps call `ui_kit.apply_theme()` and reuse its helpers rather than restyling from scratch.
