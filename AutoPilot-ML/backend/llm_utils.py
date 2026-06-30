"""
LLM Utilities for AutoPilot-ML (Local Offline Mode).
"""
import json
from typing import Optional
from langchain_community.chat_models import ChatOllama
from langchain.schema import HumanMessage, SystemMessage
from tenacity import retry, wait_exponential, stop_after_attempt
from .config import settings

def get_llm(temperature: float = 0.7, format_json: bool = False):
    """
    Get the configured Local LLM instance (Ollama).
    """
    kwargs = {
        "model": settings.DEFAULT_LLM_MODEL,
        "base_url": settings.OLLAMA_BASE_URL,
        "temperature": temperature
    }
    
    if format_json:
        kwargs["format"] = "json"
        
    return ChatOllama(**kwargs)

@retry(wait=wait_exponential(multiplier=1, min=2, max=10), stop=stop_after_attempt(3))
def generate_text_with_retry(prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.7) -> str:
    """
    Generate text using the local LLM with retry logic.
    """
    llm = get_llm(temperature=temperature)
    messages = []
    if system_prompt:
        messages.append(SystemMessage(content=system_prompt))
    messages.append(HumanMessage(content=prompt))
    
    response = llm(messages)
    return response.content

def call_llm_json(prompt: str, system_prompt: Optional[str] = None, temperature: float = 0.0) -> str:
    """
    Call LLM and ask for JSON response. Uses Ollama's native JSON format mode.
    """
    llm = get_llm(temperature=temperature, format_json=True)
    sys_prompt = (system_prompt or "") + "\n\nRespond ONLY with a valid JSON object or array."
    
    messages = []
    if sys_prompt:
        messages.append(SystemMessage(content=sys_prompt))
    messages.append(HumanMessage(content=prompt))
    
    response = llm(messages)
    content = response.content.strip()
    
    # Ollama might wrap it in markdown sometimes even with format="json"
    if content.startswith("```json"):
        content = content[7:]
    if content.startswith("```"):
        content = content[3:]
    if content.endswith("```"):
        content = content[:-3]
        
    return content.strip()
