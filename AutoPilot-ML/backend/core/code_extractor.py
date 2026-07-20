"""
Code Extractor — Shared utility for extracting code from LLM output.

De-duplicates the markdown-fence-stripping regex that was previously
duplicated across backend_engineer._clean_code_output(),
frontend_engineer, ml_engineer, and llm_service.extract_code_block().

Phase 2 cleanup item from the roadmap.
"""
import re
from typing import Optional, List, Tuple


def extract_code_block(text: str, language: str = None, default: Optional[str] = None) -> str:
    """Extract code from markdown fences, with optional language filtering.
    
    Tries these strategies in order:
    1. Extract from ```language ... ``` fence (if language specified)
    2. Extract from any ``` ... ``` fence
    3. Detect code by looking for import/def/class statements
    4. Return default or raw text
    
    Args:
        text: Raw LLM output (may contain markdown fences, preamble, etc.)
        language: Optional language hint (e.g. "python", "json")
        default: Value to return if no code found (None = return text as-is)
    
    Returns:
        Extracted code string.
    """
    if not text or not text.strip():
        return default if default is not None else ""
    
    # Strategy 1: Language-specific fence
    if language:
        pattern = rf'```{re.escape(language)}\s*(.*?)\s*```'
        match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1).strip()
    
    # Strategy 2: Any fenced code block
    match = re.search(
        r'```(?:python|javascript|typescript|json|html|css|bash|sh|txt|yaml|toml|sql)?\s*(.*?)\s*```',
        text, re.DOTALL | re.IGNORECASE
    )
    if match:
        return match.group(1).strip()
    
    # Strategy 3: Strip fence markers if they exist but aren't properly closed
    cleaned = text.strip()
    for prefix in ("```python", "```json", "```javascript", "```typescript", "```html", "```css", "```"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):]
            break
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    
    # Strategy 4: Strip conversational preamble by finding first code-like line
    if language in ("python", None):
        import_idx = cleaned.find('import ')
        from_idx = cleaned.find('from ')
        def_idx = cleaned.find('def ')
        class_idx = cleaned.find('class ')
        
        candidates = [i for i in (import_idx, from_idx, def_idx, class_idx) if i >= 0]
        if candidates:
            first_code = min(candidates)
            if first_code > 0:
                cleaned = cleaned[first_code:]
    
    return cleaned.strip() if cleaned.strip() else (default if default is not None else text.strip())


def extract_all_code_blocks(text: str) -> List[Tuple[str, str]]:
    """Extract ALL fenced code blocks from text.
    
    Returns:
        List of (language, code) tuples.
    """
    pattern = r'```(\w*)\s*(.*?)\s*```'
    matches = re.findall(pattern, text, re.DOTALL)
    return [(lang.strip() or "text", code.strip()) for lang, code in matches]


def strip_markdown_wrapper(text: str) -> str:
    """Remove markdown code fences without any other processing.
    
    Simpler than extract_code_block — just strips ```...``` wrapper.
    """
    text = text.strip()
    if text.startswith("```"):
        # Remove opening fence (with optional language tag)
        first_newline = text.find("\n")
        if first_newline > 0:
            text = text[first_newline + 1:]
        else:
            text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    return text.strip()
