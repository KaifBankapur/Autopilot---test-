import asyncio
from backend.workflow_v2 import UnifiedWorkflow, build_unified_workflow
from backend.logging_config import get_logger

logger = get_logger("test_run")

async def test_system():
    logger.info("Initializing Unified Workflow with robust settings...")
    workflow = UnifiedWorkflow(enable_checkpointing=True)
    
    logger.info("Triggering run with a dummy prompt to test pre-flight checks...")
    # This should hit initialize_node, run diagnostics, and potentially fail fast
    # if Ollama or models aren't running.
    result = await workflow.run_async("Write a hello world script")
    
    logger.info(f"Final Status: {result.status}")
    if result.status == "failed":
        logger.error(f"Error caught correctly: {result.error}")
    else:
        logger.info("Pre-flight passed and workflow initialized.")

if __name__ == "__main__":
    asyncio.run(test_system())
