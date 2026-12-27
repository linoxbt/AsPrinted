#!/bin/sh
# Started by the keeper's http service. One worker, because the queue lives in this process.
cd /home/sprite/asprinted
exec /home/sprite/venv/bin/uvicorn keeper.web:app --host 0.0.0.0 --port 8080 --workers 1 --proxy-headers --no-access-log
