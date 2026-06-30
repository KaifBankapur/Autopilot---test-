@echo off
echo =======================================
echo AutoPilot-ML Local IDE Setup
echo =======================================

echo 1. Checking Python...
python --version
if %ERRORLEVEL% neq 0 (
    echo Python is not installed. Please install Python 3.9+ and try again.
    pause
    exit /b
)

echo 2. Creating Virtual Environment...
python -m venv venv

echo 3. Installing Dependencies...
call venv\Scripts\activate
pip install -r requirements.txt

echo 4. Checking Ollama...
ollama --version
if %ERRORLEVEL% neq 0 (
    echo Ollama is not installed! 
    echo Please install Ollama from https://ollama.com/ to run local models.
    pause
    exit /b
)

echo 5. Pulling Local Model (llama3)...
echo This might take a few minutes depending on your internet connection...
ollama pull llama3

echo =======================================
echo Setup Complete!
echo Run start_autopilot.bat to launch the IDE.
echo =======================================
pause
