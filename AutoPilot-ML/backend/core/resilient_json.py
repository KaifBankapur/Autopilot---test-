import json
import re
from typing import Any, Optional
import logging

logger = logging.getLogger(__name__)

class ResilientJSONParser:
    """
    Auto-healing JSON parser designed to catch and fix common syntax errors
    produced by local LLMs (like Qwen 2.5 Coder).
    """
    
    @staticmethod
    def parse(text: str) -> Any:
        """
        Attempts to parse a string as JSON. Falls back to multiple heuristics
        to fix common LLM mistakes before failing.
        """
        text = text.strip()
        
        # 1. Try raw parse first
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
            
        # 2. Try to extract JSON block if wrapped in markdown anywhere
        json_pattern = re.compile(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", re.DOTALL)
        match = json_pattern.search(text)
        if match:
            extracted = match.group(1).strip()
            try:
                return json.loads(extracted)
            except json.JSONDecodeError:
                text = extracted # Use extracted for further heuristics
                
        # If not wrapped but has leading/trailing garbage, try to find the outermost braces
        elif text.find('{') != -1 and text.rfind('}') != -1:
            start = text.find('{')
            end = text.rfind('}') + 1
            extracted = text[start:end]
            try:
                return json.loads(extracted)
            except json.JSONDecodeError:
                text = extracted

        # 3. Fix trailing commas
        text_no_trailing = re.sub(r',\s*([\}\]])', r'\1', text)
        if text_no_trailing != text:
            try:
                return json.loads(text_no_trailing)
            except json.JSONDecodeError:
                text = text_no_trailing

        # 4. Attempt to fix basic unescaped quotes inside string values (very heuristic)
        # This is harder without a full parser, but we can try to escape quotes
        # that aren't preceded by \ and aren't immediately followed by , or } or :
        # For simplicity, we just log failure here as advanced unescaped quote fixing is risky.
        
        # Last resort: throw the original error
        return json.loads(text)
