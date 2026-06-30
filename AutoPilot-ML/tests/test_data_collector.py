from backend.core.data_collector import data_collector
import os

def test_data_collector():
    print("Testing DataCollector...")
    
    instruction = "Create a simple FastAPI endpoint."
    code = "from fastapi import FastAPI\n\napp = FastAPI()\n\n@app.get('/')\ndef read_root():\n    return {'Hello': 'World'}"
    metadata = {"status": "completed"}
    
    # Save run
    data_collector.save_run(instruction, code, metadata)
    
    # Verify file exists and has content
    filepath = data_collector.filepath
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            lines = f.readlines()
            print(f"File {filepath} exists and has {len(lines)} records.")
            print(f"Latest record:\n{lines[-1]}")
    else:
        print(f"Error: File {filepath} does not exist.")

if __name__ == "__main__":
    test_data_collector()
