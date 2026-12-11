# CLAUDE.md — Claude Opus 5.5 in VS Code Instructions

@AGENTS.md

## Claude Session Protocol (Two-Laptop Windows Workflow)
- **Canonical Self-Contained Blueprint:** `AGENTS.md` (imported above via `@AGENTS.md`) contains the complete specification for Phases 1–5 and all 110 test cases. If `@AGENTS.md` is not expanded automatically by your host extension, **read `AGENTS.md` in full at session start**.
- **Do NOT depend on external `specs/` files** — `specs/` and `results/` are gitignored and never staged.
- Enforce Python **3.11–3.14 only** (never 3.15+), zero hardcoded machine paths, dynamic `os.getenv(...)` lookups at call time, `capsys`-safe OpenTelemetry `ConsoleSpanExporter` + `structlog` JSON logging + LangSmith (`AI-Readiness-POC-01-P2`..`P5`), and mandatory `pytest --junitxml=results/phase{N}-results.xml` verification before advancing phases.
- **Handoff Rule:** Always update **Section 11 (Current Handoff Status & Next Step)** in `AGENTS.md` before committing to `main`.
- **UI Rule:** Every UI (React or Streamlit, Phases 1–5) follows the **Section 12 design language** in `AGENTS.md`. Streamlit apps call `ui_kit.apply_theme()` and reuse its helpers rather than restyling from scratch.
