"""
Prompt Engineer Agent for AutoPilot-ML.

Analyzes vague user prompts and expands them into highly detailed specifications.
"""
from typing import Dict, Any
from ..shared_state import SharedState
from ..services.llm_service import llm_service
from ..logging_config import get_logger

logger = get_logger(__name__)

def enhance_prompt(state: SharedState) -> Dict[str, Any]:
    """
    Analyzes the user request. If vague, expands it.
    If already detailed, leaves it alone.
    """
    logger.info("Prompt Engineer analyzing request...")
    user_req = state.user_request
    
    system_prompt = """You are an Expert Prompt Engineer for an AI software builder.
Your job is to analyze a user's app request. If it is vague (under 30 words or lacking specific tech stack/UI details), you must expand it into a highly detailed specification.
Include:
1. Core features
2. Tech Stack (FastAPI, React, PyTorch)
3. UI/UX Aesthetic guidelines (e.g. glassmorphism, dark mode)
4. ML model requirements

If the user's prompt is ALREADY highly detailed (> 50 words with specific instructions), simply return the exact original prompt.
Return ONLY the final prompt text. No conversational filler."""

    try:
        # Check if it needs enhancement
        if len(user_req.split()) < 30:
            logger.info("Prompt is vague. Enhancing...")
            enhanced = llm_service.chat(prompt=f"Enhance this prompt: {user_req}", system_prompt=system_prompt, temperature=0.5)
            logger.info("Prompt enhanced successfully.")
            return {"user_request": enhanced}
        else:
            logger.info("Prompt is sufficiently detailed. Skipping enhancement.")
            return {"user_request": user_req}
            
    except Exception as e:
        logger.error(f"Prompt enhancement failed: {str(e)}. Proceeding with original.")
        return {"user_request": user_req}
