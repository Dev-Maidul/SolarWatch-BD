"""Offline machine and folder check. No installs, writes or network calls."""
import platform
import shutil
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
print("Project:", root)
print("System:", platform.system(), platform.machine())
print("Python:", platform.python_version())
if sys.version_info[:2] not in {(3, 11), (3, 12)}:
    print("Prefer Python 3.11 or 3.12 for the project environment.")
for tool in ("git", "gh", "make"):
    print(tool, shutil.which(tool) or "missing")
print("Free disk (GiB):", round(shutil.disk_usage(root).free / (1024**3), 1))
missing = [name for name in ("AGENTS.md", "PLAN.md", "PROGRESS.md", "DATA.md", "README.md", ".gitignore") if not (root / name).is_file()]
if missing:
    sys.exit("Missing starter files: " + ", ".join(missing))
raw = root / "data" / "raw" / "primary"
print("Local CSV/ZIP candidates:", sum(p.is_file() and p.suffix.lower() in {".zip", ".csv"} for p in raw.rglob("*")))
print("Starter files present. Continue with the first unfinished day in PROGRESS.md.")
