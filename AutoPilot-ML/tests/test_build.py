import asyncio
from backend.workflow import run_planning_workflow
from backend.phase2_workflow import create_autopilot_workflow

async def test():
    prompt = "build me a house price prediction app"
    print(f"Original Prompt: {prompt}")
    print("-" * 50)
    print("1. Running Planning Phase (Intercepting with Prompt Engineer)...")
    state = await run_planning_workflow(prompt)
    print(f"\n[Prompt Engineer Enhanced Request]:\n{state.user_request}")
    print("\n[Project Manager Plan]:")
    for i, step in enumerate(state.plan or []):
        print(f"  {i+1}. {step}")
    
    print("-" * 50)
    print("\n2. Simulating User Approval... Running Execution Phase...")
    workflow = create_autopilot_workflow()
    final_state = await workflow.run_async(state.user_request)
    
    print("-" * 50)
    if final_state.error:
        print(f"ERROR OCCURRED: {final_state.error}")
    else:
        print(f"BUILD COMPLETE!")
        print(f"App Package Generated at: {final_state.get_artifact('download_link')}")

if __name__ == "__main__":
    asyncio.run(test())
