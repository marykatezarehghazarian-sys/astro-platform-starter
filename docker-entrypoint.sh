#!/bin/bash
set -e

# Initialize the SQLite database
cd /app/automation
python3 database.py

# If SCHEDULER=true, run the Python scheduler in background
if [ "${SCHEDULER}" = "true" ]; then
  echo "Starting Python scheduler in background..."
  python3 run.py scheduler &
fi

# Start the Astro Node.js server
cd /app
echo "Starting Astro web server on port ${PORT:-4321}..."
exec node dist/server/entry.mjs
