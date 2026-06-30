import os
import subprocess
import datetime
from ..config import settings
from ..logging_config import get_logger

logger = get_logger(__name__)

class GitManager:
    """
    Handles automatic git checkpoints before the agent performs destructive writes.
    """
    def __init__(self):
        self.repo_dir = settings.PROJECT_ROOT
        self._ensure_git_repo()

    def _ensure_git_repo(self):
        """Initializes a git repo if one doesn't exist."""
        git_dir = os.path.join(self.repo_dir, ".git")
        if not os.path.exists(git_dir):
            try:
                subprocess.run(["git", "init"], cwd=self.repo_dir, check=True, capture_output=True)
                logger.info("Initialized new git repository for automatic checkpoints.")
            except subprocess.CalledProcessError as e:
                logger.warning(f"Failed to initialize git repo: {e}")

    def checkpoint(self, message_prefix: str = "Agent Auto-Checkpoint"):
        """
        Commits all current changes in the directory.
        Returns the commit hash or None.
        """
        try:
            # Stage all changes
            subprocess.run(["git", "add", "."], cwd=self.repo_dir, check=True, capture_output=True)
            
            # Check if there are changes
            status = subprocess.run(["git", "status", "--porcelain"], cwd=self.repo_dir, capture_output=True, text=True)
            if not status.stdout.strip():
                return None # No changes to commit
                
            # Commit
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            message = f"{message_prefix}: {timestamp}"
            
            # Use `-c user.name` etc so it works even if git isn't configured globally
            subprocess.run([
                "git", 
                "-c", "user.name=AutoPilot-ML Agent", 
                "-c", "user.email=agent@autopilot.local",
                "commit", "-m", message
            ], cwd=self.repo_dir, check=True, capture_output=True)
            
            # Get hash
            log = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=self.repo_dir, capture_output=True, text=True)
            commit_hash = log.stdout.strip()
            logger.info(f"Git checkpoint created: {commit_hash} - {message}")
            return commit_hash
        except subprocess.CalledProcessError as e:
            logger.warning(f"Git checkpoint failed: {e.stderr if hasattr(e, 'stderr') else e}")
            return None

git_manager = GitManager()
