"""
SEARCH/REPLACE Diff Engine for AutoPilot-ML.

Provides the core diff format that agents use to propose targeted code changes
instead of full-file rewrites. This is the single biggest reliability lever
for small/quantized local models.

Supported formats:
  1. SEARCH/REPLACE — modify existing code in a file
  2. CREATE — create a new file from scratch
  3. DELETE — delete an entire file

The engine parses LLM output into structured DiffBlock objects, and then
applies them to the filesystem via string-match-and-replace (no AST needed).

Why string-match instead of AST?
  - Works across all languages (Python, JS, HTML, CSS, etc.)
  - Dramatically more reliable with weak models
  - The model only has to get the changed lines right
"""
import os
import re
import difflib
from typing import List, Optional, Tuple, Dict, Any
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from ..logging_config import get_logger

logger = get_logger(__name__)


class DiffAction(str, Enum):
    MODIFY = "modify"   # SEARCH/REPLACE on existing file
    CREATE = "create"   # Create a new file
    DELETE = "delete"   # Delete a file


@dataclass
class DiffBlock:
    """A single diff operation proposed by an agent."""
    filepath: str
    action: DiffAction
    search_content: str = ""       # Original code to find (for MODIFY)
    replace_content: str = ""      # New code to replace with (for MODIFY) or full content (for CREATE)
    confidence: float = 1.0        # How confident the match is (1.0 = exact)
    applied: bool = False          # Whether this block has been applied
    error: Optional[str] = None    # Error message if application failed

    def to_dict(self) -> Dict[str, Any]:
        return {
            "filepath": self.filepath,
            "action": self.action.value,
            "search_content": self.search_content[:200] + "..." if len(self.search_content) > 200 else self.search_content,
            "replace_content": self.replace_content[:200] + "..." if len(self.replace_content) > 200 else self.replace_content,
            "confidence": self.confidence,
            "applied": self.applied,
            "error": self.error,
        }


@dataclass
class DiffResult:
    """Result of applying a set of diff blocks."""
    blocks: List[DiffBlock] = field(default_factory=list)
    files_modified: List[str] = field(default_factory=list)
    files_created: List[str] = field(default_factory=list)
    files_deleted: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    @property
    def success(self) -> bool:
        return len(self.errors) == 0

    @property
    def summary(self) -> str:
        parts = []
        if self.files_modified:
            parts.append(f"Modified: {', '.join(self.files_modified)}")
        if self.files_created:
            parts.append(f"Created: {', '.join(self.files_created)}")
        if self.files_deleted:
            parts.append(f"Deleted: {', '.join(self.files_deleted)}")
        if self.errors:
            parts.append(f"Errors: {len(self.errors)}")
        return "; ".join(parts) or "No changes"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "summary": self.summary,
            "files_modified": self.files_modified,
            "files_created": self.files_created,
            "files_deleted": self.files_deleted,
            "errors": self.errors,
            "blocks": [b.to_dict() for b in self.blocks],
        }


# ================================================================
# Parser — Extract DiffBlocks from LLM output
# ================================================================

# Regex patterns for the diff format
_SEARCH_REPLACE_PATTERN = re.compile(
    r'(?:^|\n)'                             # Start of line
    r'(?:File:\s*`?([^\n`]+?)`?\s*\n)?'     # Optional: File: path/to/file.py
    r'<<<<<<< SEARCH\s*\n'                  # SEARCH marker
    r'(.*?)'                                # Search content (non-greedy)
    r'\n=======\s*\n'                        # Separator
    r'(.*?)'                                # Replace content (non-greedy)
    r'\n>>>>>>> REPLACE',                   # REPLACE marker
    re.DOTALL
)

_CREATE_PATTERN = re.compile(
    r'<<<<<<< CREATE\s+`?([^\n`]+?)`?\s*\n'  # CREATE path/to/file.py
    r'(.*?)'                                   # File content
    r'\n>>>>>>> END',                          # END marker
    re.DOTALL
)

_DELETE_PATTERN = re.compile(
    r'<<<<<<< DELETE\s+`?([^\n`]+?)`?\s*\n'  # DELETE path/to/file.py
    r'>>>>>>> END',                           # END marker
    re.DOTALL
)

# Alternative: detect file path from a preceding "### File: ..." header
_FILE_HEADER_PATTERN = re.compile(
    r'(?:^|\n)(?:#{1,3}\s*)?(?:File|Filepath|Path):\s*`?([^\n`]+?)`?\s*\n',
    re.IGNORECASE
)


def parse_diff_blocks(llm_output: str, default_filepath: str = "") -> List[DiffBlock]:
    """
    Parse LLM output containing SEARCH/REPLACE blocks into structured DiffBlocks.

    The LLM is instructed to output changes in this format:

        File: `path/to/file.py`
        <<<<<<< SEARCH
        def old_function():
            return None
        =======
        def old_function():
            return compute_result()
        >>>>>>> REPLACE

    For new files:
        <<<<<<< CREATE `path/to/new_file.py`
        <full file content>
        >>>>>>> END

    For deletions:
        <<<<<<< DELETE `path/to/file.py`
        >>>>>>> END

    Args:
        llm_output: Raw text output from the LLM.
        default_filepath: Filepath to use when none is specified in the block.

    Returns:
        List of DiffBlock objects.
    """
    blocks = []

    # 1. Parse CREATE blocks
    for match in _CREATE_PATTERN.finditer(llm_output):
        filepath = match.group(1).strip()
        content = match.group(2)
        blocks.append(DiffBlock(
            filepath=filepath,
            action=DiffAction.CREATE,
            replace_content=content,
        ))

    # 2. Parse DELETE blocks
    for match in _DELETE_PATTERN.finditer(llm_output):
        filepath = match.group(1).strip()
        blocks.append(DiffBlock(
            filepath=filepath,
            action=DiffAction.DELETE,
        ))

    # 3. Parse SEARCH/REPLACE blocks
    # First, build a map of positions to file headers
    file_headers = {}
    for match in _FILE_HEADER_PATTERN.finditer(llm_output):
        file_headers[match.end()] = match.group(1).strip()

    for match in _SEARCH_REPLACE_PATTERN.finditer(llm_output):
        # Try to get filepath from the inline "File:" in the regex
        filepath = match.group(1)

        if not filepath:
            # Try to find the closest preceding file header
            match_start = match.start()
            closest_header = None
            closest_dist = float("inf")
            for pos, header_path in file_headers.items():
                if pos <= match_start and (match_start - pos) < closest_dist:
                    closest_dist = match_start - pos
                    closest_header = header_path
            filepath = closest_header or default_filepath

        filepath = filepath.strip() if filepath else default_filepath
        search = match.group(2)
        replace = match.group(3)

        blocks.append(DiffBlock(
            filepath=filepath,
            action=DiffAction.MODIFY,
            search_content=search,
            replace_content=replace,
        ))

    # 4. Fallback: if no blocks found, check if the output looks like a full file
    #    (backward compat with agents that haven't been updated yet)
    if not blocks and default_filepath:
        # Check if it looks like raw code (starts with import, from, def, class, etc.)
        stripped = llm_output.strip()
        if stripped and any(stripped.startswith(kw) for kw in
                           ("import ", "from ", "def ", "class ", "const ", "function ",
                            "<!DOCTYPE", "<html", "export ", "#!", "package ")):
            logger.warning(
                "No SEARCH/REPLACE blocks found in LLM output. "
                "Treating entire output as a CREATE block for backward compatibility.",
                filepath=default_filepath,
            )
            blocks.append(DiffBlock(
                filepath=default_filepath,
                action=DiffAction.CREATE,
                replace_content=stripped,
            ))

    return blocks


# ================================================================
# Applier — Apply DiffBlocks to the filesystem
# ================================================================

def _normalize_whitespace(text: str) -> str:
    """Normalize line endings and trailing whitespace for matching."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return "\n".join(line.rstrip() for line in lines)


def _fuzzy_find_and_replace(
    file_content: str,
    search: str,
    replace: str,
    similarity_threshold: float = 0.6,
) -> Tuple[Optional[str], float]:
    """
    Attempt to find the search block in file_content, using exact match first,
    then falling back to fuzzy matching.

    Returns:
        (new_content, confidence) — None if no match found.
    """
    # Normalize both for matching
    norm_content = _normalize_whitespace(file_content)
    norm_search = _normalize_whitespace(search)

    # 1. Exact match (fast path)
    if norm_search in norm_content:
        # Apply on original content (preserve original whitespace)
        new_content = file_content.replace(search, replace, 1)
        if new_content == file_content:
            # Try with normalized versions
            new_content = norm_content.replace(norm_search, replace, 1)
        return new_content, 1.0

    # 2. Fuzzy match — find the most similar block of the same line count
    search_lines = norm_search.strip().split("\n")
    content_lines = norm_content.split("\n")
    search_len = len(search_lines)

    if search_len == 0:
        return None, 0.0

    best_ratio = 0.0
    best_start = -1

    for i in range(len(content_lines) - search_len + 1):
        candidate = "\n".join(content_lines[i : i + search_len])
        ratio = difflib.SequenceMatcher(None, norm_search, candidate).ratio()
        if ratio > best_ratio:
            best_ratio = ratio
            best_start = i

    if best_ratio >= similarity_threshold and best_start >= 0:
        # Replace the best-matching block
        result_lines = (
            content_lines[:best_start]
            + replace.split("\n")
            + content_lines[best_start + search_len:]
        )
        return "\n".join(result_lines), best_ratio

    return None, 0.0


def apply_diff_blocks(
    blocks: List[DiffBlock],
    workspace_root: str,
    dry_run: bool = False,
) -> DiffResult:
    """
    Apply a list of DiffBlocks to the filesystem.

    Args:
        blocks: List of DiffBlock objects to apply.
        workspace_root: Root directory of the workspace.
        dry_run: If True, validate but don't write to disk.

    Returns:
        DiffResult with success/failure information.
    """
    result = DiffResult(blocks=blocks)

    for block in blocks:
        try:
            # Resolve full path safely
            full_path = os.path.normpath(os.path.join(workspace_root, block.filepath))

            # Security check: ensure path doesn't escape workspace
            if not full_path.startswith(os.path.normpath(workspace_root)):
                block.error = f"Security: path escapes workspace: {block.filepath}"
                result.errors.append(block.error)
                continue

            if block.action == DiffAction.CREATE:
                if not dry_run:
                    os.makedirs(os.path.dirname(full_path), exist_ok=True)
                    with open(full_path, "w", encoding="utf-8") as f:
                        f.write(block.replace_content)
                block.applied = True
                result.files_created.append(block.filepath)
                logger.info("Created file", filepath=block.filepath)

            elif block.action == DiffAction.DELETE:
                if os.path.exists(full_path):
                    if not dry_run:
                        os.remove(full_path)
                    block.applied = True
                    result.files_deleted.append(block.filepath)
                    logger.info("Deleted file", filepath=block.filepath)
                else:
                    block.error = f"File not found for deletion: {block.filepath}"
                    result.errors.append(block.error)

            elif block.action == DiffAction.MODIFY:
                if not os.path.exists(full_path):
                    block.error = f"File not found for modification: {block.filepath}"
                    result.errors.append(block.error)
                    continue

                with open(full_path, "r", encoding="utf-8", errors="replace") as f:
                    original_content = f.read()

                new_content, confidence = _fuzzy_find_and_replace(
                    original_content,
                    block.search_content,
                    block.replace_content,
                )

                if new_content is None:
                    block.error = (
                        f"SEARCH block not found in {block.filepath}. "
                        f"The code may have changed since the agent read it."
                    )
                    block.confidence = 0.0
                    result.errors.append(block.error)
                    continue

                block.confidence = confidence
                if confidence < 1.0:
                    logger.warning(
                        "Fuzzy match applied",
                        filepath=block.filepath,
                        confidence=f"{confidence:.2f}",
                    )

                if not dry_run:
                    with open(full_path, "w", encoding="utf-8") as f:
                        f.write(new_content)

                block.applied = True
                if block.filepath not in result.files_modified:
                    result.files_modified.append(block.filepath)
                logger.info("Modified file", filepath=block.filepath, confidence=f"{confidence:.2f}")

        except Exception as e:
            block.error = str(e)
            result.errors.append(f"{block.filepath}: {str(e)}")
            logger.error("Failed to apply diff block", filepath=block.filepath, error=str(e))

    return result


# ================================================================
# Prompt Instructions — Tell the LLM how to output diffs
# ================================================================

DIFF_FORMAT_INSTRUCTIONS = """
## Output Format: SEARCH/REPLACE Blocks

You MUST output your changes as SEARCH/REPLACE blocks. Do NOT output entire files.

### To modify existing code:
```
File: `path/to/file.py`
<<<<<<< SEARCH
def old_function():
    return None
=======
def old_function():
    return compute_result()
>>>>>>> REPLACE
```

### To create a new file:
```
<<<<<<< CREATE `path/to/new_file.py`
import os

def new_function():
    pass
>>>>>>> END
```

### To delete a file:
```
<<<<<<< DELETE `path/to/file.py`
>>>>>>> END
```

### Rules:
1. The SEARCH block must EXACTLY match existing code in the file (including whitespace and indentation)
2. Include enough context lines in SEARCH to uniquely identify the location
3. You can output multiple SEARCH/REPLACE blocks for the same file
4. Keep changes minimal — only include lines that actually change
5. Always specify the file path
"""
