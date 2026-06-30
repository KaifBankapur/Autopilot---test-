import json
import os
import threading
from typing import Dict, Any

from ..logging_config import get_logger

logger = get_logger(__name__)

class DataCollector:
    """Logs successful runs to a JSONL file for future model fine-tuning."""
    
    def __init__(self, filepath: str = "data/finetune_dataset.jsonl"):
        self.filepath = filepath
        self._lock = threading.Lock()
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(self.filepath), exist_ok=True)
        
    def save_run(self, instruction: str, generated_code: str, metadata: Dict[str, Any] = None):
        """Append a high-quality example to the JSONL dataset."""
        if not instruction or not generated_code:
            return
            
        record = {
            "instruction": instruction,
            "output": generated_code,
        }
        if metadata:
            record["metadata"] = metadata
            
        with self._lock:
            try:
                with open(self.filepath, "a", encoding="utf-8") as f:
                    f.write(json.dumps(record) + "\n")
                logger.info(f"Saved fine-tuning record to {self.filepath}")
            except Exception as e:
                logger.error(f"Failed to save fine-tuning record: {str(e)}")

# Global singleton
data_collector = DataCollector()
