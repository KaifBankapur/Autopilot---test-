"""
Test Ollama integration for AutoPilot-ML Phase 3.
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from llm.ollama_service import get_ollama_service

def test_ollama_service():
    """Test the Ollama service."""
    print("Testing Ollama integration...")
    
    # Get service instance
    service = get_ollama_service()
    
    # Check availability
    available = service.is_available()
    print(f"Ollama service available: {available}")
    
    # Get available models
    models = service.get_available_models()
    print(f"Available models: {models}")
    
    # Test generation (will use mock if not available)
    test_prompt = "What is machine learning?"
    response = service.generate(test_prompt)
    print(f"Test generation (first 200 chars): {response[:200]}...")
    
    # Test structured generation
    test_format = {"answer": "string", "confidence": 0.95}
    structured = service.generate_structured("What is 2+2?", test_format)
    print(f"Structured output: {structured}")
    
    return True

if __name__ == "__main__":
    success = test_ollama_service()
    sys.exit(0 if success else 1)