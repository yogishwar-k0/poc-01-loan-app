"""One-command setup for any laptop:  py -3.14 scripts\\bootstrap.py   (or python3.12 scripts/bootstrap.py)

Run it with any Python 3.11-3.14. It creates a local virtual environment (reusing `.venv` or `venv` if one
exists), installs the Python and frontend dependencies, creates `.env` from `.env.example` (and migrates any
leftover `.env.local` keys into `.env`), builds the vector store when a Gemini key is present, then runs the
environment check. Nothing generated here is committed.
"""
import argparse
import re
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY_MIN, PY_MAX = (3, 11), (3, 14)


def venv_python(folder: Path) -> Path:
    return folder / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def _parse_non_empty_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip()
        if key and val.strip("\"'"):
            values[key] = val
    return values


def merge_env_values(env_path: Path, updates: dict[str, str]) -> int:
    """Write non-empty `updates` into `env_path`, updating existing keys in place or appending new ones."""
    if not updates:
        return 0
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    applied: set[str] = set()
    for idx, line in enumerate(lines):
        match = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        if match and match.group(1) in updates:
            key = match.group(1)
            lines[idx] = f"{key}={updates[key]}"
            applied.add(key)
    missing = [k for k in updates if k not in applied]
    if missing:
        if lines and lines[-1].strip():
            lines.append("")
        for key in missing:
            lines.append(f"{key}={updates[key]}")
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(updates)


def setup_env_file() -> None:
    env_file = ROOT / ".env"
    example = ROOT / ".env.example"
    legacy_local = ROOT / ".env.local"

    if env_file.exists():
        print("  .env already exists")
    elif example.exists():
        shutil.copy(example, env_file)
        print("  created .env from .env.example: open .env and add GOOGLE_API_KEY and LANGCHAIN_API_KEY")

    if legacy_local.exists():
        updates = _parse_non_empty_env(legacy_local)
        if not env_file.exists() and example.exists():
            shutil.copy(example, env_file)
        migrated = merge_env_values(env_file, updates)
        legacy_local.unlink()
        print(f"  migrated {migrated} non-empty setting(s) from leftover .env.local into .env and removed .env.local")


def has_gemini_key() -> bool:
    """True if `.env` holds a real non-empty GOOGLE_API_KEY (the vector store needs it to embed the manual)."""
    values = _parse_non_empty_env(ROOT / ".env")
    val = values.get("GOOGLE_API_KEY", "").strip("\"'")
    return bool(val) and not val.startswith(("your-", "replace-"))


def run(command: list, **kwargs) -> int:
    print("  $", " ".join(str(c) for c in command))
    return subprocess.call([str(c) for c in command], **kwargs)


def main() -> int:
    parser = argparse.ArgumentParser(description="Set up the POC-01 project on this laptop.")
    parser.add_argument("--skip-node", action="store_true", help="do not run npm install")
    parser.add_argument("--no-ingest", action="store_true", help="do not build the vector store")
    args = parser.parse_args()

    version = sys.version_info[:2]
    if not PY_MIN <= version <= PY_MAX:
        print(f"Python {sys.version.split()[0]} is not supported (need 3.11-3.14, never 3.15+).\n"
              "Run this script with a supported interpreter, e.g.  py -3.14 scripts\\bootstrap.py")
        return 1

    print("1/5 Virtual environment")
    existing = next((f for f in (ROOT / ".venv", ROOT / "venv") if venv_python(f).exists()), None)
    folder = existing or ROOT / ".venv"
    if existing is None:
        print(f"  creating {folder.name}")
        venv.create(folder, with_pip=True)
    python = venv_python(folder)
    print(f"  using {folder.name} ({python})")

    print("2/5 Python packages")
    if run([python, "-m", "pip", "install", "--upgrade", "pip"]) or \
            run([python, "-m", "pip", "install", "-r", ROOT / "requirements.txt"]):
        print("pip install failed. Check the error above (a corporate proxy may need pip configured).")
        return 1
    # pip-system-certs makes every Gemini/LangSmith HTTPS call fail with infinite recursion in truststore.
    run([python, "-m", "pip", "uninstall", "-y", "pip-system-certs"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print("3/5 Frontend packages")
    npm = shutil.which("npm")
    if args.skip_node or not npm:
        print("  skipped" + ("" if args.skip_node else " (npm not found; install Node 18+ for the React frontend)"))
    elif run([npm, "install"], cwd=ROOT / "frontend"):
        print("  npm install failed; the Python parts still work.")

    print("4/5 Environment file (.env)")
    setup_env_file()

    print("5/5 Environment check")
    status = run([python, ROOT / "scripts" / "doctor.py"])
    if status == 0 and not args.no_ingest and not (ROOT / "chroma_db").exists() and has_gemini_key():
        print("\nBuilding the vector store (python rag/ingest.py)")
        if run([python, ROOT / "rag" / "ingest.py"], cwd=ROOT):
            print("  ingest failed; fix the Gemini key/network, then run: python rag/ingest.py")

    print(f"\nDone. Activate the environment with:  {folder.name}\\Scripts\\Activate.ps1  (Windows)  |  "
          f"source {folder.name}/bin/activate")
    print("Then see SETUP.md for the run commands. Re-check any time with: python scripts/doctor.py")
    return status


if __name__ == "__main__":
    sys.exit(main())
