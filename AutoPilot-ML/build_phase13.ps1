param (
    [switch]$SkipIDEBuild = $false
)

Write-Host "============================================="
Write-Host "AutoPilot-ML Phase 13: Packaging & Distribution"
Write-Host "============================================="

$RepoRoot = Get-Location
$VenvPath = "$RepoRoot\venv"
$BackendDist = "$RepoRoot\dist_backend"
$FinalDist = "$RepoRoot\dist\AutoPilot-ML-Win64"

# 1. Setup VENV and Install Requirements
Write-Host "`n[1/5] Setting up Python Environment for Backend..."
if (-not (Test-Path $VenvPath)) {
    Write-Host "Creating Virtual Environment..."
    python -m venv $VenvPath
}
Write-Host "Installing requirements..."
& "$VenvPath\Scripts\pip.exe" install -r "$RepoRoot\requirements.txt"
& "$VenvPath\Scripts\pip.exe" install pyinstaller

# 2. Freeze the Backend with PyInstaller
Write-Host "`n[2/5] Freezing Python Backend..."
if (Test-Path $BackendDist) { Remove-Item -Recurse -Force $BackendDist }
New-Item -ItemType Directory -Force -Path $BackendDist | Out-Null
& "$VenvPath\Scripts\pyinstaller.exe" --name "AutoPilot-ML-Backend" --onefile --distpath $BackendDist "$RepoRoot\run.py"
# Wait, `run.py` launches PyWebView. The actual backend is `backend/api/main.py` but `run.py` orchestrates it. 
# Let's freeze run.py so that `run.exe` can be the entry point. But wait, run.py uses webview. We might need to copy backend folder or use --collect-all backend.
& "$VenvPath\Scripts\pyinstaller.exe" --name "AutoPilot-ML-Backend" --onefile --collect-all backend --distpath $BackendDist "$RepoRoot\run.py"

# 3. Build the IDE Frontend
if (-not $SkipIDEBuild) {
    Write-Host "`n[3/5] Building AutoPilot IDE (VS Code Fork)..."
    Set-Location "$RepoRoot\autopilot-ide"
    # Wait for the gulp task if it's already running, but since we're scripting it:
    npm run gulp vscode-win32-x64
    Set-Location $RepoRoot
} else {
    Write-Host "`n[3/5] Skipping IDE build as requested."
}

# 4. Assemble Distribution
Write-Host "`n[4/5] Assembling Final Distribution..."
if (Test-Path $FinalDist) { Remove-Item -Recurse -Force $FinalDist }
New-Item -ItemType Directory -Force -Path $FinalDist | Out-Null

$IdeBuildPath = "$RepoRoot\autopilot-ide\..\VSCode-win32-x64" # Usually gulp puts it parallel to the source folder
if (Test-Path $IdeBuildPath) {
    Write-Host "Copying IDE files..."
    Copy-Item -Recurse -Force "$IdeBuildPath\*" "$FinalDist\"
} else {
    Write-Host "WARNING: IDE Build path not found at $IdeBuildPath. Make sure the gulp build succeeded."
}

Write-Host "Copying Backend executable..."
Copy-Item "$BackendDist\AutoPilot-ML-Backend.exe" "$FinalDist\"

# 5. Create Installer using Inno Setup
Write-Host "`n[5/5] Creating Installer with Inno Setup..."
# Note: Requires Inno Setup installed.
$InnoSetupCompiler = "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if (Test-Path $InnoSetupCompiler) {
    & $InnoSetupCompiler "$RepoRoot\setup.iss"
} else {
    Write-Host "Inno Setup compiler not found. You can compile setup.iss manually."
}

Write-Host "`n============================================="
Write-Host "Phase 13 Packaging Complete!"
Write-Host "============================================="
