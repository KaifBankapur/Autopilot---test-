import asyncio
import subprocess
import threading
import os
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from ..logging_config import get_logger

logger = get_logger(__name__)
terminal_router = APIRouter(prefix="/ws")

@terminal_router.websocket("/terminal")
async def terminal_endpoint(websocket: WebSocket):
    await websocket.accept()
    
    workspace_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    
    try:
        # Start cmd.exe in the workspace directory (cmd.exe handles pipe output better than powershell)
        process = subprocess.Popen(
            ["cmd.exe"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=workspace_dir,
            bufsize=0 # Unbuffered binary
        )
    except Exception as e:
        await websocket.send_text(f"Failed to start terminal: {str(e)}\r\n")
        await websocket.close()
        return

    loop = asyncio.get_running_loop()

    def output_reader():
        try:
            while True:
                # Read up to 1024 bytes. Blocks until at least 1 byte is available.
                data = process.stdout.read(1024)
                if not data:
                    break
                text = data.decode('utf-8', errors='replace')
                
                # We must use run_coroutine_threadsafe to send from a background thread
                asyncio.run_coroutine_threadsafe(websocket.send_text(text), loop)
        except Exception as e:
            logger.debug(f"Terminal output reader closed: {e}")

    reader_thread = threading.Thread(target=output_reader, daemon=True)
    reader_thread.start()

    try:
        while True:
            data = await websocket.receive_text()
            if process.poll() is not None:
                # Process died
                break
            if process.stdin:
                if data == '\r':
                    data = '\r\n'
                process.stdin.write(data.encode('utf-8'))
                process.stdin.flush()
    except WebSocketDisconnect:
        logger.info("Terminal websocket disconnected")
    except Exception as e:
        logger.error(f"Terminal websocket error: {str(e)}")
    finally:
        try:
            process.terminate()
        except:
            pass
