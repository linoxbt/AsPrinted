#!/bin/sh
# Started by the bench service on the template and on every fork.
cd /home/sprite/asprinted
exec .venv/bin/uvicorn bench.app:app --host 0.0.0.0 --port 8080 --no-access-log
