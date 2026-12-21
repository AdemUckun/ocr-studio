#!/bin/sh
set -eu

# Navigate to script directory
cd "$(dirname "$0")"

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
    .venv/bin/pip install --upgrade pip
fi

# Update dependencies
echo "Installing/Updating dependencies..."
.venv/bin/pip install -r requirements.txt

# Execute the application
exec .venv/bin/python -m ocr_studio.app "$@"
