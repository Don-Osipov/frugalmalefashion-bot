#!/bin/bash

# Startup script for r/frugalmalefashion Deal Bot

echo "================================================"
echo "  r/frugalmalefashion Deal Bot"
echo "================================================"
echo ""

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "ERROR: .env file not found!"
    echo "Please copy .env.example to .env and configure it:"
    echo "  cp .env.example .env"
    echo "  nano .env"
    exit 1
fi

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Virtual environment not found. Creating..."
    python3 -m venv venv

    if [ $? -ne 0 ]; then
        echo "ERROR: Failed to create virtual environment"
        exit 1
    fi

    echo "Installing dependencies..."
    source venv/bin/activate
    pip install --upgrade pip
    pip install -r requirements.txt

    # Download NLTK data
    echo "Downloading NLTK data..."
    python -c "import nltk; nltk.download('vader_lexicon')"

    echo ""
    echo "Setup complete!"
    echo ""
else
    source venv/bin/activate
fi

# Check if config file exists
if [ ! -f "config/config.yaml" ]; then
    echo "ERROR: config/config.yaml not found!"
    exit 1
fi

# Create data directory if it doesn't exist
mkdir -p data

# Run the bot
echo "Starting bot..."
echo ""
echo "Press Ctrl+C to stop"
echo ""

python src/main.py

# Deactivate virtual environment on exit
deactivate
