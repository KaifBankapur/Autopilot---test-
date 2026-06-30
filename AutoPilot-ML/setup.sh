#!/bin/bash
echo "======================================="
echo "AutoPilot-ML Local IDE Setup"
echo "======================================="

echo "1. Checking Python..."
if ! command -v python3 &> /dev/null; then
    echo "Python3 is not installed. Please install Python 3.9+ and try again."
    exit 1
fi

echo "2. Creating Virtual Environment..."
python3 -m venv venv

echo "3. Installing Dependencies..."
source venv/bin/activate
pip install -r requirements.txt

echo "4. Checking Ollama..."
if ! command -v ollama &> /dev/null; then
    echo "Ollama is not installed!"
    echo "Please install Ollama from https://ollama.com/ to run local models."
    exit 1
fi

echo "5. Pulling Local Model (llama3)..."
echo "This might take a few minutes depending on your internet connection..."
ollama pull llama3

echo "======================================="
echo "Setup Complete!"
echo "Run ./start_autopilot.sh to launch the IDE."
echo "======================================="
