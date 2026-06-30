import subprocess
import sys

def pull_ollama_model(model_name: str):
    """Pulls a model from the Ollama registry."""
    print(f"Ensuring model '{model_name}' is available locally...")
    print("This may take a few minutes depending on your internet connection.")
    try:
        # Run ollama pull and stream output to console
        process = subprocess.Popen(
            ["ollama", "pull", model_name],
            stdout=sys.stdout,
            stderr=sys.stderr,
            text=True
        )
        process.wait()
        
        if process.returncode == 0:
            print(f"\n[SUCCESS] Model '{model_name}' is ready to use!")
        else:
            print(f"\n[ERROR] Failed to pull model '{model_name}'.")
            print("Please ensure Ollama is installed and running, then try manually:")
            print(f"ollama pull {model_name}")
            sys.exit(1)
            
    except FileNotFoundError:
        print("\n[ERROR] 'ollama' command not found.")
        print("Please install Ollama from https://ollama.com and ensure it is in your system PATH.")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] An unexpected error occurred: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    # We default to the 1.5b ultra-fast model for maximum compatibility
    default_model = "qwen2.5-coder:1.5b"
    pull_ollama_model(default_model)
