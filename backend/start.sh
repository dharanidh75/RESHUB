#!/bin/bash

# Move to backend directory
cd "$(dirname "$0")"

# Start the RQ worker in the background (if Redis is running)
echo "Starting RQ Worker..."
../.venv/bin/python worker.py &
WORKER_PID=$!

# Start Gunicorn with Uvicorn workers
echo "Starting Gunicorn Web Server on port 8000..."
../.venv/bin/gunicorn main:app -c gunicorn_conf.py

# When Gunicorn stops, kill the worker
kill $WORKER_PID
