#!/usr/bin/env bash
# Run the Streamlit app with the repo root on PYTHONPATH
export PYTHONPATH=.
"$(pwd)/.venv/bin/streamlit" run app.py --server.port 8501 --server.headless true