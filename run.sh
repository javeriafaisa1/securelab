#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -d "venv" ]; then
    echo "Creating venv..."
    python3 -m venv venv
    source venv/bin/activate
    pip install -q -r requirements.txt
else
    source venv/bin/activate
fi
echo "Launching SecureLab OS dashboard on http://localhost:8501"
streamlit run dashboard/app.py --server.port 8501
