import os
import sys
import json
import time

# Ensure backend can be imported
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.workflow_v2 import UnifiedWorkflow
from backend.services.llm_service import llm_service

def check_ollama():
    """Verify that Ollama is running before starting the tests."""
    print("Checking Ollama availability...")
    if not llm_service.is_available():
        print("ERROR: Ollama server is not running or unreachable at the configured URL.")
        print("Please start Ollama before running the webapp generation tests.")
        return False
        
    print(f"Ollama is reachable. Default model configured: {llm_service.default_model}")
    if not llm_service.ensure_model(llm_service.default_model):
        print(f"WARNING: Default model '{llm_service.default_model}' might not be pulled locally.")
        print(f"Please run `ollama pull {llm_service.default_model}`.")
        # We will continue anyway, the LLM service might throw LLMModelNotFoundError
    return True

def generate_report(level: int, name: str, state, duration: float):
    """Generates a Markdown report for the test execution."""
    filename = f"test_level{level}_completion.md"
    
    with open(filename, "w", encoding="utf-8") as f:
        f.write(f"# Test Completion Report: Level {level} - {name}\n\n")
        
        f.write(f"**Execution Time**: {duration:.2f} seconds\n")
        f.write(f"**Final Status**: `{state.status}`\n")
        f.write(f"**Error (if any)**: {state.error}\n\n")
        
        f.write("## Execution Summary\n")
        summary = state.get_execution_summary()
        f.write(f"- Total Steps: {summary['total_steps']}\n")
        f.write(f"- Completed: {summary['completed']}\n")
        f.write(f"- Failed: {summary['failed']}\n")
        f.write(f"- Skipped: {summary['skipped']}\n\n")
        
        f.write("## LLM Telemetry\n")
        stats = state.metadata.get("llm_session_stats", {})
        f.write(f"- Total API Calls: {stats.get('total_calls', 0)}\n")
        f.write(f"- Total Tokens Used: {stats.get('total_tokens', 0)}\n")
        f.write(f"- Success Rate: {stats.get('success_rate', 0.0) * 100}%\n\n")
        
        f.write("## Generated Artifacts\n")
        f.write("```json\n")
        f.write(json.dumps(state.artifacts, indent=2, default=str))
        f.write("\n```\n\n")
        
        f.write("## Agent Ledger (Messages)\n")
        for msg in state.messages:
            f.write(f"- **{msg.role}** [{msg.message_type}]: {msg.content}\n")
            
    print(f"Report generated: {filename}")

def run_tests():
    if not check_ollama():
        return
        
    print("\nInitializing Unified Workflow v2...")
    workflow = UnifiedWorkflow(enable_checkpointing=False)
    
    test_cases = [
        {
            "level": 1,
            "name": "Static Landing Page",
            "prompt": "Create a modern, static HTML/CSS landing page for a coffee shop named 'Beans & Bytes'. No backend required."
        },
        {
            "level": 2,
            "name": "FastAPI Backend",
            "prompt": "Create a simple FastAPI backend with a /menu endpoint that returns a list of coffees. Include a basic unit test."
        }
    ]
    
    for case in test_cases:
        print(f"\n{'='*50}")
        print(f"Running Test Level {case['level']}: {case['name']}")
        print(f"Prompt: {case['prompt']}")
        print(f"{'='*50}\n")
        
        start_time = time.time()
        try:
            state = workflow.run(case["prompt"])
            duration = time.time() - start_time
            print(f"Workflow completed with status: {state.status}")
            generate_report(case["level"], case["name"], state, duration)
        except Exception as e:
            duration = time.time() - start_time
            print(f"Workflow crashed: {str(e)}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    run_tests()
