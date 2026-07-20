import asyncio
import sys
import os
sys.path.insert(0, os.getcwd())
from backend.workflow_v2 import UnifiedWorkflow

async def main():
    print("Initializing AutoPilot-ML Workflow...")
    workflow = UnifiedWorkflow(enable_checkpointing=False)
    prompt = "Create a simple calculator web app using HTML, CSS, and JS. Save the files to a folder named 'calculator_app' in the generated_apps directory."
    print(f"Submitting prompt: '{prompt}'")
    try:
        async for node, state in workflow.run_async_stream(prompt, thread_id="cli-run"):
            print(f"[{node}] Status: {state.status}")
            if hasattr(state, 'messages') and state.messages:
                last_msg = state.messages[-1]
                if isinstance(last_msg, dict):
                    print(f"  -> {last_msg.get('role')}: {str(last_msg.get('content'))[:150]}...")
                else:
                    print(f"  -> {last_msg.role}: {str(last_msg.content)[:150]}...")
        print("\n--- WORKFLOW COMPLETE ---")
    except Exception as e:
        print(f"\n--- ERROR ---")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
