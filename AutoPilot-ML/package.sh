#!/bin/bash
set -e

echo "============================================="
echo "AutoPilot-ML: Linux/WSL2 Cross-Compilation Build"
echo "============================================="

REPO_ROOT=$(pwd)
VENV_PATH="$REPO_ROOT/venv"
BACKEND_DIST="$REPO_ROOT/dist_backend"
FINAL_DIST="$REPO_ROOT/dist/AutoPilot-ML-Win64"

# 1. Setup Python Environment
echo -e "\n[1/4] Setting up Python Environment..."
if [ ! -d "$VENV_PATH" ]; then
    python3 -m venv "$VENV_PATH"
fi
source "$VENV_PATH/bin/activate"
pip install -r requirements.txt
pip install pyinstaller

# 2. Freeze Backend
echo -e "\n[2/4] Freezing Python Backend..."
rm -rf "$BACKEND_DIST"
mkdir -p "$BACKEND_DIST"
pyinstaller --name "AutoPilot-ML-Backend" --onefile --distpath "$BACKEND_DIST" "$REPO_ROOT/run.py"

# 3. Build IDE with electron-builder
echo -e "\n[3/4] Building IDE via electron-builder (Cross-compiling for Windows)..."
cd "$REPO_ROOT/autopilot-ide"
# Ensure dependencies are installed
yarn install
# Run the build process, using electron-builder for Windows
npx electron-builder --win --x64

# 4. Assemble
echo -e "\n[4/4] Assembly Complete. Check autopilot-ide/dist for the executable installer."
echo "============================================="
