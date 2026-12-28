#!/bin/sh
# Started by the keeper's desk service. It stays behind Fly's sign-in and only adds runs to the queue;
# the http service's process runs the one worker.
cd /home/sprite/asprinted
exec /home/sprite/venv/bin/uvicorn keeper.web:desk --host 0.0.0.0 --port 8081 --workers 1 --proxy-headers --no-access-log
