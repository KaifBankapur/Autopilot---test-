# AutoPilot-ML Local IDE

AutoPilot-ML is a highly resilient, completely offline agentic builder. It uses local LLMs via Ollama to plan and generate applications, including complex 3D Web UI generation and robust FastAPI backends.

## Features
- **100% Offline**: Private, local processing powered by Ollama.
- **AutoPilot IDE**: A modern web interface to chat with the system and instantly preview generated apps.
- **Zero-Failure Backend**: 4-layer defense-in-depth architecture with Pybreaker circuit breakers, Tenacity retries, and AST syntax-verifying agents.
- **Dynamic 3D Generation**: Capable of outputting Three.js applications dynamically.

## Getting Started

### Prerequisites
1. Python 3.9+
2. [Ollama](https://ollama.com/) installed and running.

### One-Click Setup (Recommended)
1. Run `setup.bat` (Windows) or `./setup.sh` (Unix). This creates the environment and pulls the `llama3` model.
2. Run `start_autopilot.bat` (Windows) or `./start_autopilot.sh` (Unix). This starts the server and opens the IDE in your browser.

### Manual Setup
```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
ollama pull llama3
python run.py
```
Then open `http://localhost:8000` in your browser.