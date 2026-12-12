"""One-command setup for any laptop:  py -3.12 scripts\\bootstrap.py   (or python3.12 scripts/bootstrap.py)

Run it with any Python 3.11-3.14. It creates a local virtual environment (reusing `.venv` or `venv` if one
exists), installs the Python and frontend dependencies, creates `.env.local` from its template, builds the
vector store when a Gemini key is present, then runs the environment check. Nothing here is committed: the
virtual environment, node_modules and chroma_db are rebuilt locally from requirements.txt / package-lock.json.
"""
import argparse
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY_MIN, PY_MAX = (3, 11), (3, 14)


def venv_python(folder: Path) -> Path:
    return folder / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def has_gemini_key() -> bool:
    """True if .env.local holds a non-empty GOOGLE_API_KEY (the vector store needs it to embed the manual)."""
    path = ROOT / ".env.local"
    if not path.exists():
        return False
    for line in path.read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == "GOOGLE_API_KEY" and value.strip().strip("\"'"):
            return True
    return False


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
              "Run this script with a supported interpreter, e.g.  py -3.12 scripts\\bootstrap.py")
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

    print("4/5 Private settings")
    local, example = ROOT / ".env.local", ROOT / ".env.local.example"
    if local.exists():
        print("  .env.local already exists")
    elif example.exists():
        shutil.copy(example, local)
        print("  created .env.local: open it and add GOOGLE_API_KEY and LANGCHAIN_API_KEY")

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
