#!/bin/bash
# Double-click in Finder or run ./run_demo.command. Nothing is installed here.
set -eu
PROJECT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$PROJECT_DIR"
echo "Starting AI CloudOps Incident Assistant…"
fail() {
  echo "$1"
  echo "See README.md for manual setup. No files or packages were installed."
  if [ -t 0 ]; then read -r -p "Press Return to close…" _reply; fi
  exit 1
}
[ -x "$PROJECT_DIR/.venv/bin/python" ] || fail "Missing .venv/bin/python. Create the project's virtual environment first."
"$PROJECT_DIR/.venv/bin/python" -u "$PROJECT_DIR/startup_check.py" || fail "Startup checks did not pass. Follow the message above before retrying."
echo "Checking local Ollama and the installed model…"
"$PROJECT_DIR/.venv/bin/python" -u "$PROJECT_DIR/launch_demo.py" || fail "The demo could not start or exited with an error."
