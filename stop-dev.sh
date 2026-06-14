#!/bin/bash
echo "Stopping Z-code dev servers..."
PIDS=$(lsof -ti tcp:8000 2>/dev/null)
if [ -n "$PIDS" ]; then
  echo "Stopping backend (pid $PIDS)"
  kill -9 $PIDS 2>/dev/null || true
fi
PIDS=$(lsof -ti tcp:3000 2>/dev/null)
if [ -n "$PIDS" ]; then
  echo "Stopping frontend (pid $PIDS)"
  kill -9 $PIDS 2>/dev/null || true
fi
echo "Done."
