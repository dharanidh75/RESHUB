#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec python -m uvicorn main:app --no-access-log --host 0.0.0.0 --port "${PORT:-8000}"
