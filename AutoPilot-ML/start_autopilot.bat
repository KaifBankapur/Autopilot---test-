@echo off
echo Starting AutoPilot-ML Local IDE...
if exist venv\Scripts\activate call venv\Scripts\activate

echo Booting up AI models and Native Application...
python run.py
pause
