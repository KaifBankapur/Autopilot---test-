import os
import json
import datetime
from ..config import settings
from ..logging_config import get_logger

logger = get_logger(__name__)

class AuditLogger:
    """
    Local-only structured audit log for all agent actions.
    Ensures an immutable local trail of modifications.
    """
    def __init__(self):
        self.log_file = os.path.join(os.path.dirname(settings.LOG_FILE), "agent_audit.jsonl")
        
    def log_action(self, agent_name: str, action_type: str, details: dict):
        """
        Log an agent action to disk.
        """
        entry = {
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "agent": agent_name,
            "action": action_type,
            "details": details
        }
        
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception as e:
            logger.error(f"Failed to write to audit log: {e}")

audit_logger = AuditLogger()
