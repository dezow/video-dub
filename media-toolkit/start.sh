#!/bin/bash
# Launch MediaKit — http://localhost:7842
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ ! -d ".venv_linux" ]; then
    echo "Creating Linux venv..."
    python3 -m venv .venv_linux
    .venv_linux/bin/pip install -q --upgrade pip
    .venv_linux/bin/pip install -q -r requirements.txt
    echo "Venv ready."
fi

source .venv_linux/bin/activate
python app.py
