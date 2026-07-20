"""
WebSocket routes for real-time IDE streaming.
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Dict
import asyncio
import os
from ..workflow_v2 import run_planning_workflow, create_autopilot_workflow
from ..services.llm_service import set_stream_callback, set_override_model
from ..logging_config import get_logger
import json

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
        
        try:
            payload = json.loads(data)
            user_request = payload.get("user_request", data)
            mode = payload.get("mode", "agent")
            model = payload.get("model")
            attachments = payload.get("attachments", [])
            
            if attachments:
                user_request += "\n\n### Attached Files Context:\n"
                for att in attachments:
                    user_request += f"==== {att.get('filename', 'Attachment')} ====\n{att.get('content', '')}\n\n"
                    
            import re
            import os
            at_files = re.findall(r'@([\w\.\/\-\\]+)', user_request)
            if at_files:
                user_request += "\n\n### Referenced Files Context:\n"
                for f in set(at_files): # Deduplicate
                    if os.path.isfile(f):
                        try:
                            with open(f, 'r', encoding='utf-8') as file_obj:
                                user_request += f"==== {f} ====\n{file_obj.read()}\n\n"
                        except Exception as e:
                            logger.error(f"Failed to read context file {f}: {e}")
                            
            if model:
                set_override_model(model)
        except (json.JSONDecodeError, TypeError):
            user_request = data
            mode = "agent"
            
        # 1. Run Phase 1 (Planning / Chat)
        state = await run_planning_workflow(user_request, mode=mode, thread_id=client_id)
        
        if mode in ["chat", "edit", "debug"]:
            # Just send the response and finish
            key = f"{mode}_response"
            chat_response = state.get_artifact(key, "No response generated.")
            await manager.send_message(f"PLAN_READY|{chat_response}", client_id)
            await manager.send_message("SUCCESS|", client_id)
            await stream_queue.put(None)
            await reader_task
            return

        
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
        # create_autopilot_workflow() returns the same singleton instance
        # that run_planning_workflow() used, so the checkpoint is shared.
        workflow = create_autopilot_workflow()
        
        # If architect mode, we don't resume execution. We just finish after the plan.
        if mode == "architect":
            await manager.send_message("SUCCESS|", client_id)
            await stream_queue.put(None)
            await reader_task
            return
            
        # Phase 6: Live task streaming to IDE
        async for node_name, state_update in workflow.run_async_stream(user_request, resume_from_plan=True, thread_id=client_id):
            if node_name == "advance_step":
                await manager.send_message("STEP_STATUS|completed", client_id)
            else:
                await manager.send_message(f"STEP_STATUS|{node_name}|running", client_id)
                
            if "messages" in state_update:
                for msg in state_update["messages"]:
                    role = getattr(msg, 'type', None) or (msg.get("role") if isinstance(msg, dict) else "system")
                    content = getattr(msg, 'content', None) or (msg.get("content") if isinstance(msg, dict) else "")
                    # Send a short preview of the message to the IDE
                    await manager.send_message(f"AGENT_MSG|{role}|{str(content)[:150]}", client_id)

        # Get final state after streaming completes
        final_state = workflow.get_state(client_id)
        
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
