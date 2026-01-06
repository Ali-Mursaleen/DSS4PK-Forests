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
"$(pwd)/.venv/bin/streamlit" run app.py --server.port 8501 --server.headless true &

echo "Done. The app should be reachable at http://localhost:8501"
echo "If you need to stop it, find the streamlit process and kill it (e.g., pkill -f streamlit)."