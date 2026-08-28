#!/bin/bash

# Move to backend directory
cd "$(dirname "$0")"

# Start Gunicorn with Uvicorn workers
echo "Starting Gunicorn Web Server on port 8000..."
../.venv/bin/gunicorn main:app -c gunicorn_conf.py
