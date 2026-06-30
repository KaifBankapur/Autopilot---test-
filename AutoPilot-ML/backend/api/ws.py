"""
WebSocket routes for real-time IDE streaming.
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Dict
import asyncio
import os
from ..workflow_v2 import run_planning_workflow, create_autopilot_workflow
from ..services.llm_service import set_stream_callback
from ..logging_config import get_logger

logger = get_logger(__name__)
ws_router = APIRouter(prefix="/ws")

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, client_id: str):
        await websocket.accept()
        self.active_connections[client_id] = websocket

    def disconnect(self, client_id: str):
        if client_id in self.active_connections:
            del self.active_connections[client_id]

    async def send_message(self, message: str, client_id: str):
        if client_id in self.active_connections:
            await self.active_connections[client_id].send_text(message)

manager = ConnectionManager()

@ws_router.websocket("/build/{client_id}")
async def websocket_build_endpoint(websocket: WebSocket, client_id: str):
    """Real-time build execution stream via WebSocket."""
    await manager.connect(websocket, client_id)
    try:
        data = await websocket.receive_text()
        logger.info(f"WS Build triggered for {client_id}")
        
        # Setup Streaming Queue
        loop = asyncio.get_running_loop()
        stream_queue = asyncio.Queue()
        
        def stream_callback(chunk: str):
            """Sync callback invoked by LLM service in a background thread."""
            asyncio.run_coroutine_threadsafe(stream_queue.put(chunk), loop)
            
        set_stream_callback(stream_callback)
        
        # Background task to drain queue to WebSocket
        async def stream_reader():
            while True:
                chunk = await stream_queue.get()
                if chunk is None: # Sentinel value
                    break
                # Stream the raw LLM chunk to the frontend
                await manager.send_message(f"LLM_STREAM|{chunk}", client_id)
        
        reader_task = asyncio.create_task(stream_reader())
        
        await manager.send_message("STATUS: Planning Phase Started...", client_id)
        
        # 1. Run Phase 1 (Planning)
        state = await run_planning_workflow(data, thread_id=client_id)
        
        # Format the plan into markdown
        plan_md = f"# Implementation Plan\n\n**Enhanced Prompt:** {state.user_request}\n\n## Tasks:\n"
        for i, step in enumerate(state.plan or []):
            step_name = step.get('name', 'Unknown')
            step_agent = step.get('agent', 'Unknown')
            step_desc = step.get('description', '')
            plan_md += f"{i+1}. **{step_name}** ({step_agent}): {step_desc}\n"
            
        await manager.send_message(f"PLAN_READY|{plan_md}", client_id)
        
        # 2. Wait for User Approval (HITL)
        user_response = await websocket.receive_text()
        if user_response != "APPROVE":
            logger.info(f"User rejected the plan: {client_id}")
            await manager.send_message("ERROR: Build aborted by user. Please try a different prompt.", client_id)
            manager.disconnect(client_id)
            return
            
        await manager.send_message("STATUS: Execution Phase Started...", client_id)
        
        # 3. Resume Execution from the Checkpoint
        workflow = create_autopilot_workflow()
        final_state = await workflow.run_async(data, resume_from_plan=True, thread_id=client_id)
        
        if final_state.error:
            await manager.send_message(f"ERROR: {final_state.error}", client_id)
        else:
            # 3. Stream generated code to the IDE Editor for the "Ghost Typing" effect
            ml_code = final_state.get_artifact("ml_training_code")
            if ml_code:
                await manager.send_message("FILE_CREATE|train.py", client_id)
                # Stream the code in chunks of 10 characters
                chunk_size = 10
                for i in range(0, len(ml_code), chunk_size):
                    chunk = ml_code[i:i+chunk_size]
                    await manager.send_message(f"FILE_STREAM|train.py|{chunk}", client_id)
                    await asyncio.sleep(0.01) # Small delay for smooth animation
            
            # Send Final Success
            download_link = final_state.get_artifact("download_link")
            # Extract relative path for static mount
            rel_path = os.path.basename(download_link) if download_link else ""
            await manager.send_message(f"SUCCESS|{rel_path}", client_id)
            
        # Clean up streaming
        await stream_queue.put(None)
        await reader_task
            
    except WebSocketDisconnect:
        manager.disconnect(client_id)
        logger.info(f"WS disconnected: {client_id}")
    except Exception as e:
        logger.error(f"WS error: {str(e)}")
        await manager.send_message(f"ERROR: {str(e)}", client_id)
        manager.disconnect(client_id)
