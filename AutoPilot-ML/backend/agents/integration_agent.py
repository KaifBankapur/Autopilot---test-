"""
Integration Agent for AutoPilot-ML Phase 3.

This agent packages everything into a downloadable zip file with Docker sandboxing capabilities.
"""
import os
import shutil
import zipfile
import time
from typing import Dict, Any, List
from ..shared_state import SharedState
from ..api.security import safe_join
from ..logging_config import get_logger

logger = get_logger(__name__)

class IntegrationAgent:
    """Integration Agent that packages the application with Docker compose."""
    
    def __init__(self):
        self.output_dir = "generated_apps"
        
    def _create_docker_files(self, package_dir: str, state: SharedState):
        """Generate Dockerfile and docker-compose.yml for the packaged app."""
        
        # Backend Dockerfile
        backend_dockerfile = """FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
"""
        with open(safe_join(package_dir, "backend", "Dockerfile"), "w") as f:
            f.write(backend_dockerfile)

        # Determine frontend Dockerfile based on package.json presence
        frontend_dir = safe_join(package_dir, "frontend")
        frontend_dockerfile = ""
        is_node = os.path.exists(safe_join(frontend_dir, "package.json"))
        
        if is_node:
            frontend_dockerfile = """FROM node:18-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
"""
        else:
            frontend_dockerfile = """FROM python:3.10-slim
WORKDIR /app
COPY . .
CMD ["python", "-m", "http.server", "8080"]
"""
        with open(safe_join(frontend_dir, "Dockerfile"), "w") as f:
            f.write(frontend_dockerfile)

        # docker-compose.yml
        frontend_port = "5173:5173" if is_node else "8080:8080"
        
        docker_compose = f"""version: '3.8'
services:
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    volumes:
      - ./backend:/app
      - ./models:/app/models

  frontend:
    build: ./frontend
    ports:
      - "{frontend_port}"
    volumes:
      - ./frontend:/app
    depends_on:
      - backend
"""
        with open(safe_join(package_dir, "docker-compose.yml"), "w") as f:
            f.write(docker_compose)
            
    def _package_application(self, state: SharedState) -> str:
        logger.info("Packaging application...")
        
        safe_name = "".join(c if c.isalnum() else "_" for c in state.user_request[:30]) if state.user_request else "app"
        app_name = f"autopilot_{safe_name}"
        
        package_dir = safe_join(os.getcwd(), self.output_dir, app_name)
        os.makedirs(package_dir, exist_ok=True)
        
        # Copy backend
        backend_dir = state.get_artifact("backend_dir")
        if backend_dir and os.path.exists(backend_dir):
            dest_backend = safe_join(package_dir, "backend")
            shutil.copytree(backend_dir, dest_backend, dirs_exist_ok=True)
            
        # Copy frontend
        frontend_dir = state.get_artifact("frontend_dir")
        if frontend_dir and os.path.exists(frontend_dir):
            dest_frontend = safe_join(package_dir, "frontend")
            shutil.copytree(frontend_dir, dest_frontend, dirs_exist_ok=True)
            
        # Copy ML script if exists
        ml_script = state.get_artifact("ml_script_path")
        if ml_script and os.path.exists(ml_script):
            dest_ml = safe_join(package_dir, "ml_pipeline")
            os.makedirs(dest_ml, exist_ok=True)
            shutil.copy(ml_script, dest_ml)
            
        # Add Docker files
        self._create_docker_files(package_dir, state)
        
        readme = f"""# AutoPilot-ML Generated App

## Quick Start (Docker)
1. Ensure Docker and docker-compose are installed.
2. Run `docker-compose up --build`
3. Access Frontend at http://localhost:{'5173' if os.path.exists(safe_join(package_dir, 'frontend', 'package.json')) else '8080'}
4. Access Backend API at http://localhost:8000

## Architecture
- `backend/` - FastAPI Server
- `frontend/` - Web UI
- `docker-compose.yml` - Container configuration
"""
        # M3: Append warning if dataset was synthetic
        if getattr(state, "dataset_source", "") == "synthetic":
            readme += """
## ⚠️ Data Warning
**Note:** The machine learning model in this repository was trained on **synthetic data** because a valid dataset was not provided during generation. This means the model's predictions are NOT based on real-world patterns and should not be used in production without being retrained on actual data.
"""

        with open(safe_join(package_dir, "README.md"), "w") as f:
            f.write(readme)
            
        # Zip
        zip_path = safe_join(os.getcwd(), self.output_dir, f"{app_name}.zip")
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, _, files in os.walk(package_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, package_dir)
                    zipf.write(file_path, arcname)
                    
        logger.info("Application packaged", zip_path=zip_path)
        return zip_path

    def run(self, state: SharedState) -> SharedState:
        logger.info("Integration Agent starting task")
        
        try:
            zip_path = self._package_application(state)
            
            state.update_artifact("download_link", zip_path)
            state.update_artifact("build_status", "success")
            state.status = "packaged"
            
            logger.info("Integration Agent completed successfully.")
        except Exception as e:
            logger.error("Packaging failed", error=str(e))
            state.error = f"Packaging failed: {str(e)}"
            state.status = "integration_failed"
            
        return state