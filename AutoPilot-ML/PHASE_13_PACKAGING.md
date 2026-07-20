# AutoPilot-ML Phase 13: Packaging & Distribution

This document outlines the final packaging configuration and distribution artifacts for the AutoPilot-ML IDE.

## 1. What is Bundled (Offline Capable)
The following components are fully self-contained within the offline installer (`AutoPilot-ML-Setup.exe`), requiring NO internet connection to operate:
- **Core Native IDE**: The completely rebranded VS Code-based electron frontend (activity bar, file explorer, Code editor with syntax highlighting).
- **AutoPilot-ML Backend API**: The Python FastAPI service and 6-agent orchestration pipeline, frozen into a standalone executable (`AutoPilot-ML-Backend.exe`) via PyInstaller. Python and pip are no longer required to run the backend.
- **Local Database**: Thread history, chat messages, and memory checkpoints are persisted locally in the application's unique `dataFolderName`.
- **Pre-packaged UI Shell**: The webview chat shell is statically built into the extension VSIX (`autopilot-ml-extension-0.0.1.vsix`) which is loaded directly by the IDE.
- **Local Model Weights**: Local models like the mic speech-to-text whisper model and local Ollama hooks.

## 2. What Still Requires Internet Connection
The following features explicitly require an active internet connection to function as designed:
- **Extensions Marketplace (Open VSX)**: Downloading and installing new community extensions.
- **Context Agents (`@Web`, `@Docs`)**: The DataEngineerAgent requires internet access to perform live web queries and scrape external documentation sites for RAG.
- **Version Control (Publish to GitHub)**: OAuth and pushing to remote repositories.
- **Auto-Update Channel**: Optional updates for the Electron app binaries.

## 3. Data Privacy Guarantee
All local codebase interactions, chat histories, and generated artifacts never leave the local machine by default. No telemetry or "phone home" analytics are enabled in the backend executable, retaining strict local-first adherence.

## 4. Build Instructions
To re-build the distribution from source:
1. Run `build_phase13.ps1`.
2. This script creates the Python virtual environment, uses `PyInstaller` to freeze the `backend` into a standalone `.exe`.
3. It natively orchestrates the `gulp vscode-win32-x64` compilation inside `autopilot-ide`.
4. It combines the built Electron frontend and PyInstaller backend into `dist/AutoPilot-ML-Win64`.
5. Finally, `ISCC.exe` packages the distribution into a single installer via `setup.iss`.

---
*MIT License retained as per microsoft/vscode redistribution guidelines.*
