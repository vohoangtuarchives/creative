#!/bin/bash
# Creative House — Autonomous Mode Launcher
set -e

cd "$(dirname "$0")/.."
PROJECT_ROOT="$(pwd)"
VENV="$PROJECT_ROOT/orchestrator/venv"

# Ensure venv exists
if [ ! -d "$VENV" ]; then
    echo "[ERROR] Virtualenv not found: $VENV"
    exit 1
fi

# Activate venv
source "$VENV/bin/activate"

# Ensure paths
export PYTHONPATH="$PROJECT_ROOT/orchestrator:$PROJECT_ROOT/narrative:$PYTHONPATH"
export CREATIVE_HOUSE_DIR="$PROJECT_ROOT"

# Run master loop
cd "$PROJECT_ROOT/orchestrator/autonomous"
exec python3 master_loop.py
