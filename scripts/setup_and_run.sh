#!/usr/bin/env bash
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "Setting up virtual environment at $ROOT/.venv (if missing)"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

echo "Activating venv and installing requirements..."
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

chmod +x ./scripts/run_app.sh

echo "Starting Streamlit app in background (port 8501)."
export PYTHONPATH=.
# Run the runner in the venv so it can forward Ctrl-C properly
"$(pwd)/.venv/bin/python" scripts/run_server.py &

echo "Done. The app should be reachable at http://localhost:8501"
echo "To stop it, bring the job to foreground and press Ctrl-C, or kill the process (e.g., pkill -f run_server.py or pkill -f streamlit)."