"""Standard-library-only startup checks, before loading third-party packages."""

import os
from pathlib import Path
import subprocess
import sys

# macOS sys/stat.h: SF_DATALESS. Python 3.11's stat module does not expose it.
SF_DATALESS = 0x40000000
IMPORT_TIMEOUT_SECONDS = 30


def find_offloaded_file(directory: Path) -> Path | None:
    """Inspect metadata only; reading an offloaded file could block on retrieval."""
    flags = getattr(directory.stat(), "st_flags", None)
    if flags is None:  # Windows has no macOS file flags. Skip the directory scan.
        return None
    if flags & SF_DATALESS:
        return directory
    for current, directories, filenames in os.walk(directory):
        for name in directories + filenames:
            path = Path(current) / name
            if getattr(path.lstat(), "st_flags", 0) & SF_DATALESS:
                return path
    return None


def main(project: Path | None = None) -> int:
    project = project or Path(__file__).resolve().parent
    print("Checking that Python dependencies are stored locally…", flush=True)
    try:
        offloaded = find_offloaded_file(project / ".venv")
    except OSError:
        print("Cannot inspect the virtual environment. Check file availability and permissions.", flush=True)
        return 1
    if offloaded:
        print(
            "Startup paused: macOS has offloaded virtual-environment files (dataless).\n"
            "Python cannot load them until their contents are downloaded.\n"
            "In Finder, select this project folder and choose Download Now / Keep Downloaded\n"
            "if available. Allow the download to finish, check free disk space, then retry.\n"
            "No model inference or cloud AI request has started.",
            flush=True,
        )
        return 1
    print(f"Checking Python imports ({IMPORT_TIMEOUT_SECONDS}-second limit)…", flush=True)
    code = (
        "import importlib\n"
        "for name in ('streamlit', 'pydantic', 'dotenv', 'httpx2', 'openai'):\n"
        " print('  Loading ' + name + '…', flush=True)\n"
        " importlib.import_module(name)\n"
    )
    try:
        result = subprocess.run(
            [sys.executable, "-u", "-c", code], cwd=project,
            timeout=IMPORT_TIMEOUT_SECONDS, stderr=subprocess.DEVNULL, check=False,
        )
    except subprocess.TimeoutExpired:
        print("Dependency loading timed out. Check local file availability and disk space before retrying.", flush=True)
        return 1
    except OSError:
        print("Could not start the dependency check. Verify the project's virtual environment.", flush=True)
        return 1
    if result.returncode:
        print("A dependency could not load. See README.md for virtual-environment setup.", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
