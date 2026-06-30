"""
Launcher for AutoPilot-ML with preflight checks.
"""
import sys
import os
import httpx
import uvicorn

def print_status(name: str, status: bool, details: str = ""):
    icon = "[OK]" if status else "[FAIL]"
    print(f"{icon} {name:<20} | {details}")

def check_python():
    v = sys.version_info
    ok = v.major == 3 and v.minor >= 10
    print_status("Python Version", ok, f"{v.major}.{v.minor}.{v.micro}")
    return ok

def check_dependencies():
    try:
        import fastapi
        import chromadb
        import ollama
        import webview
        print_status("Dependencies", True, "Installed")
        return True
    except ImportError as e:
        print_status("Dependencies", False, f"Missing: {e.name}")
        return False

def check_ollama():
    try:
        # Avoid importing backend modules until deps are verified
        from backend.config import settings
        from backend.services.llm_service import llm_service
        
        ok = llm_service.is_available()
        if ok:
            print_status("Ollama Server", True, "Reachable")
            has_model = llm_service.ensure_model()
            print_status("LLM Model", has_model, settings.DEFAULT_LLM_MODEL)
            return True
        else:
            print_status("Ollama Server", False, "Unreachable")
            return False
    except Exception as e:
        print_status("Ollama Server", False, str(e))
        return False

def run_preflight():
    print("="*50)
    print("AutoPilot-ML Preflight Checks")
    print("="*50)
    
    ok_py = check_python()
    ok_deps = check_dependencies()
    
    if not (ok_py and ok_deps):
        print("\nFATAL: Preflight checks failed. Cannot start.")
        sys.exit(1)
        
    check_ollama()
    
    print("="*50)
    print("Starting Uvicorn Server...")
    print("="*50)

if __name__ == "__main__":
    run_preflight()
    
    import threading
    import webview
    import time
    
    def start_server():
        uvicorn.run("backend.api.main:app", host="127.0.0.1", port=8000, reload=False)
        
    # Start the backend API in a background thread
    t = threading.Thread(target=start_server, daemon=True)
    t.start()
    
    # Wait a moment for FastAPI to initialize
    time.sleep(1.5)
    
    print("="*50)
    print("Launching Native Desktop Window...")
    print("="*50)
    
    # Open the UI in a native OS window
    webview.create_window('AutoPilot-ML Local IDE', 'http://127.0.0.1:8000', width=1280, height=800)
    webview.start(debug=False)