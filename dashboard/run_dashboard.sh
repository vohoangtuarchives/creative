#!/bin/bash
cd "$(dirname "$0")/.."
source orchestrator/venv/bin/activate
cd dashboard
exec uvicorn main:app --host 0.0.0.0 --port 8080 --reload
