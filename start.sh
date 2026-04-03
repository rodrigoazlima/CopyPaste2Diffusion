#!/usr/bin/env bash

# Check if Python is available
if ! command -v python &> /dev/null; then
    echo "Error: Python is not installed or not in PATH"
    exit 1
fi

# Create .env file from example if it doesn't exist
if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env file"
fi

# Install dependencies if needed
pip install -q -r requirements.txt 2>/dev/null || true

# Run the main CLI entry point
python -m src.main "$@"

exit $?