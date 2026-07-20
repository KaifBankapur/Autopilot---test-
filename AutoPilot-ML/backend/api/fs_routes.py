import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter(prefix="/api/workspace", tags=["Workspace"])

# Let's set the workspace to the root project directory so we can see all files
WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

class FileContent(BaseModel):
    path: str
    content: str

class FolderRequest(BaseModel):
    path: str

def get_tree(dir_path: str):
    tree = []
    try:
        for entry in os.scandir(dir_path):
            # Skip hidden files/folders and large environment/build directories
            if entry.name.startswith('.') or entry.name in ['__pycache__', 'venv', 'env', 'node_modules', 'dist', 'build']:
                continue
                
            is_dir = entry.is_dir()
            node = {
                "name": entry.name,
                "path": os.path.relpath(entry.path, WORKSPACE_DIR).replace('\\', '/'),
                "type": "folder" if is_dir else "file"
            }
            if is_dir:
                # We won't eagerly fetch children for very large workspaces to prevent freezing,
                # but for this scale, it's fine.
                node["children"] = get_tree(entry.path)
            tree.append(node)
    except PermissionError:
        pass # Skip folders we don't have access to
    return sorted(tree, key=lambda x: (x["type"] != "folder", x["name"]))

@router.get("/files")
async def list_files():
    """Returns the entire workspace file tree recursively."""
    try:
        if not os.path.exists(WORKSPACE_DIR):
            os.makedirs(WORKSPACE_DIR, exist_ok=True)
        return {"tree": get_tree(WORKSPACE_DIR)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/file")
async def read_file(path: str):
    """Reads a specific file from the workspace."""
    # Prevent directory traversal attacks by validating path
    full_path = os.path.abspath(os.path.join(WORKSPACE_DIR, path))
    if not full_path.startswith(WORKSPACE_DIR):
        raise HTTPException(status_code=403, detail="Access denied")
        
    if not os.path.exists(full_path):
        raise HTTPException(status_code=404, detail="File not found")
        
    try:
        with open(full_path, "r", encoding="utf-8") as f:
            content = f.read()
        return {"content": content}
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Cannot read binary files")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/file")
async def save_file(file_data: FileContent):
    """Saves content to a file in the workspace."""
    full_path = os.path.abspath(os.path.join(WORKSPACE_DIR, file_data.path))
    if not full_path.startswith(WORKSPACE_DIR):
        raise HTTPException(status_code=403, detail="Access denied")
        
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    try:
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(file_data.content)
        return {"status": "success", "message": f"Saved {file_data.path}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/folder")
async def create_folder(folder_data: FolderRequest):
    """Creates a new folder in the workspace."""
    full_path = os.path.abspath(os.path.join(WORKSPACE_DIR, folder_data.path))
    if not full_path.startswith(WORKSPACE_DIR):
        raise HTTPException(status_code=403, detail="Access denied")
        
    try:
        os.makedirs(full_path, exist_ok=True)
        return {"status": "success", "message": f"Created folder {folder_data.path}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
