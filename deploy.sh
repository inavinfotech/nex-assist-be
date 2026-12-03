#!/bin/bash

# Exit immediately if any command exits with a non-zero status
set -e

echo "=== Starting NexAssist Backend Deployment ==="

# Navigate to the backend directory (where this script is located)
cd "$(dirname "$0")"

# 1. Pull latest changes from dev branch
echo "Pulling latest changes from origin dev..."
git pull origin dev

# 2. Check and install python dependencies
if [ -f "requirements.txt" ]; then
    if [ -d "../venv" ]; then
        echo "Checking and installing python packages..."
        ../venv/bin/python -m pip install -r requirements.txt
    elif [ -d "venv" ]; then
        echo "Checking and installing python packages..."
        ./venv/bin/python -m pip install -r requirements.txt
    else
        echo "Warning: virtual environment not found, skipping package installation."
    fi
fi

# 3. Apply database migrations
if [ -f "./scripts/migrate.sh" ]; then
    echo "Running database migrations..."
    ./scripts/migrate.sh apply
else
    echo "Warning: migrate.sh not found, skipping database migrations."
fi

# 4. Restart the backend systemd service
echo "Restarting the backend service (in-nexassisit-be)..."
sudo systemctl restart in-nexassisit-be

echo "=== NexAssist Backend Deployment Completed Successfully ==="

