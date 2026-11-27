#!/bin/sh
# Lint, then seed, then serve. A lint error or a failed seed stops the
# container before it serves, so a bad manuscript never goes live.
set -e
cd "$(dirname "$0")"
python3 tools/lint.py
python3 tools/seed.py --out "${DATA_DIR:-/srv/data}/board.db"
cd app
exec gunicorn -c gunicorn.conf.py app:app
