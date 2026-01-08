#!/usr/bin/env bash
# Run the Streamlit app with the repo root on PYTHONPATH
export PYTHONPATH=.
# launch the Python runner which forwards Ctrl-C to Streamlit
"$(pwd)/.venv/bin/python" scripts/run_server.py