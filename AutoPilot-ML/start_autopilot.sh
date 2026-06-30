#!/bin/bash
echo "Starting AutoPilot-ML Local IDE..."
source venv/bin/activate

# Try to open the default browser based on OS
if which xdg-open > /dev/null
then
  xdg-open http://localhost:8000 &
elif which gnome-open > /dev/null
then
  gnome-open http://localhost:8000 &
elif which open > /dev/null
then
  open http://localhost:8000 &
fi

# Start the server
python -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000
