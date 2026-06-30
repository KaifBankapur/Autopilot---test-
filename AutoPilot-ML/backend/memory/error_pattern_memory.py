"""
Error Pattern Memory Module for AutoPilot-ML Phase 3.

Stores and retrieves error-fix patterns with persistence and learning capabilities.
Implements the error-driven learning system described in Phase 3.
"""
import os
import json
import hashlib
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

from ..logging_config import get_logger
logger = get_logger(__name__)


class ErrorPatternMemory:
    """Persistent memory for error-fix patterns with learning capabilities."""
    
    def __init__(self, persist_directory: str = "./memory_data/error_patterns"):
        """
        Initialize error pattern memory.
        
        Args:
            persist_directory: Directory where error patterns are stored.
        """
        self.persist_directory = persist_directory
        os.makedirs(persist_directory, exist_ok=True)
        
        # File paths
        self.patterns_file = os.path.join(persist_directory, "patterns.json")
        self.stats_file = os.path.join(persist_directory, "stats.json")
        
        # Initialize Semantic Matching via ChromaDB
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
        try:
            self.client = chromadb.PersistentClient(
                path=os.path.join(persist_directory, "chroma"),
                settings=Settings(allow_reset=True)
            )
            self.collection = self.client.get_or_create_collection(
                name="error_patterns",
                metadata={"hnsw:space": "cosine"}
            )
        except Exception as e:
            logger.error("Failed to initialize ChromaDB for ErrorMemory", error=str(e))
            self.client = None
            self.collection = None
        
        # Load existing patterns
        self.patterns = self._load_patterns()
        self.stats = self._load_stats()
        
        # Default patterns for common errors
        self._initialize_default_patterns()
        self._sync_to_chroma()
        
    def _sync_to_chroma(self):
        """Sync loaded JSON patterns into ChromaDB for vector search."""
        if not self.collection or not self.patterns:
            return
            
        # Ensure we don't duplicate
        existing_count = self.collection.count()
        if existing_count >= len(self.patterns):
            return
            
        docs = []
        metadatas = []
        ids = []
        embeddings = []
        
        for err_msg, data in self.patterns.items():
            pattern_id = hashlib.md5(err_msg.encode()).hexdigest()
            docs.append(err_msg)
            metadatas.append({"fix_type": data.get("fix_type", "unknown")})
            ids.append(pattern_id)
            embeddings.append(self.model.encode(err_msg).tolist())
            
        if ids:
            self.collection.add(
                documents=docs,
                metadatas=metadatas,
                ids=ids,
                embeddings=embeddings
            )
            logger.info(f"Synced {len(ids)} error patterns to ChromaDB.")
    
    def _load_patterns(self) -> Dict[str, Dict[str, Any]]:
        """Load error patterns from disk."""
        if os.path.exists(self.patterns_file):
            try:
                with open(self.patterns_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {}
        return {}
    
    def _load_stats(self) -> Dict[str, Any]:
        """Load statistics from disk."""
        if os.path.exists(self.stats_file):
            try:
                with open(self.stats_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {"total_errors": 0, "patterns_learned": 0, "llm_calls_saved": 0}
        return {"total_errors": 0, "patterns_learned": 0, "llm_calls_saved": 0}
    
    def _save_patterns(self):
        """Save error patterns to disk."""
        with open(self.patterns_file, 'w') as f:
            json.dump(self.patterns, f, indent=2)
    
    def _save_stats(self):
        """Save statistics to disk."""
        with open(self.stats_file, 'w') as f:
            json.dump(self.stats, f, indent=2)
    
    def _initialize_default_patterns(self):
        """Initialize with default error patterns if none exist."""
        if not self.patterns:
            default_patterns = {
                "ModuleNotFoundError: No module named 'fastapi'": {
                    "fix_type": "pip_install",
                    "package": "fastapi",
                    "description": "Install missing FastAPI package",
                    "success_count": 10,
                    "last_used": datetime.now().isoformat(),
                    "created": datetime.now().isoformat()
                },
                "ModuleNotFoundError: No module named 'gradio'": {
                    "fix_type": "pip_install",
                    "package": "gradio",
                    "description": "Install missing Gradio package",
                    "success_count": 8,
                    "last_used": datetime.now().isoformat(),
                    "created": datetime.now().isoformat()
                },
                "ModuleNotFoundError: No module named 'uvicorn'": {
                    "fix_type": "pip_install",
                    "package": "uvicorn[standard]",
                    "description": "Install missing Uvicorn package",
                    "success_count": 7,
                    "last_used": datetime.now().isoformat(),
                    "created": datetime.now().isoformat()
                },
                "Address already in use": {
                    "fix_type": "change_port",
                    "service": "backend",
                    "description": "Change port because it's already in use",
                    "success_count": 5,
                    "last_used": datetime.now().isoformat(),
                    "created": datetime.now().isoformat()
                },
                "Connection refused": {
                    "fix_type": "wait_retry",
                    "description": "Wait and retry connection",
                    "success_count": 12,
                    "last_used": datetime.now().isoformat(),
                    "created": datetime.now().isoformat()
                },
                "FileNotFoundError": {
                    "fix_type": "create_file",
                    "description": "Create missing file",
                    "success_count": 3,
                    "last_used": datetime.now().isoformat(),
                    "created": datetime.now().isoformat()
                }
            }
            self.patterns = default_patterns
            self._save_patterns()
    
    def get_pattern_for_error(self, error_message: str) -> Optional[Dict[str, Any]]:
        """
        Find a matching pattern for the given error message.
        
        Args:
            error_message: The error message to match.
            
        Returns:
            Pattern dictionary if found, None otherwise.
        """
        # Update statistics
        self.stats["total_errors"] = self.stats.get("total_errors", 0) + 1
        
        # Try semantic match using ChromaDB first
        if self.collection and self.collection.count() > 0:
            try:
                query_embedding = self.model.encode(error_message).tolist()
                results = self.collection.query(
                    query_embeddings=[query_embedding],
                    n_results=1
                )
                
                if results and results.get('distances') and len(results['distances'][0]) > 0:
                    distance = results['distances'][0][0]
                    similarity = 1.0 - distance
                    
                    # If high similarity (> 0.85), treat it as a match
                    if similarity > 0.85:
                        matched_doc = results['documents'][0][0]
                        # Look up exact details in JSON pattern dictionary
                        if matched_doc in self.patterns:
                            pattern_data = self.patterns[matched_doc]
                            pattern_data["last_used"] = datetime.now().isoformat()
                            pattern_data["success_count"] = pattern_data.get("success_count", 0) + 1
                            self.stats["llm_calls_saved"] = self.stats.get("llm_calls_saved", 0) + 1
                            self._save_patterns()
                            self._save_stats()
                            logger.info(f"Semantic match found for error! Similarity: {similarity:.2f}")
                            return pattern_data
            except Exception as e:
                logger.error("Error during semantic error matching", error=str(e))
        
        # Fallback to Try exact match and partial match
        for pattern, pattern_data in self.patterns.items():
            if pattern in error_message:
                # Update usage statistics
                pattern_data["last_used"] = datetime.now().isoformat()
                pattern_data["success_count"] = pattern_data.get("success_count", 0) + 1
                self.stats["llm_calls_saved"] = self.stats.get("llm_calls_saved", 0) + 1
                self._save_patterns()
                self._save_stats()
                return pattern_data
        
        error_first_line = error_message.split('\n')[0].strip()
        for pattern, pattern_data in self.patterns.items():
            if pattern in error_first_line or error_first_line in pattern:
                pattern_data["last_used"] = datetime.now().isoformat()
                pattern_data["success_count"] = pattern_data.get("success_count", 0) + 1
                self.stats["llm_calls_saved"] = self.stats.get("llm_calls_saved", 0) + 1
                self._save_patterns()
                self._save_stats()
                return pattern_data
        
        return None
    
    def add_pattern(self, error_message: str, fix_info: Dict[str, Any]) -> str:
        """
        Add a new error-fix pattern to memory.
        
        Args:
            error_message: The error message (or signature).
            fix_info: Dictionary containing fix information.
            
        Returns:
            Pattern ID (hash of error message).
        """
        # Create pattern ID
        pattern_id = hashlib.md5(error_message.encode()).hexdigest()
        
        # Create pattern data
        pattern_data = {
            **fix_info,
            "success_count": 1,
            "last_used": datetime.now().isoformat(),
            "created": datetime.now().isoformat(),
            "error_message": error_message[:200]  # Store truncated error for reference
        }
        
        # Add to patterns
        self.patterns[error_message] = pattern_data
        
        # Update statistics
        self.stats["patterns_learned"] = self.stats.get("patterns_learned", 0) + 1
        
        # Save to disk
        self._save_patterns()
        self._save_stats()
        
        # Add to vector DB
        if self.collection:
            try:
                self.collection.add(
                    documents=[error_message],
                    metadatas=[{"fix_type": fix_info.get("fix_type", "unknown")}],
                    ids=[pattern_id],
                    embeddings=[self.model.encode(error_message).tolist()]
                )
            except Exception as e:
                logger.error("Failed to add new pattern to ChromaDB", error=str(e))
        
        return pattern_id
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get error pattern memory statistics."""
        return {
            **self.stats,
            "total_patterns": len(self.patterns),
            "most_used_patterns": sorted(
                [(k, v.get("success_count", 0)) for k, v in self.patterns.items()],
                key=lambda x: x[1],
                reverse=True
            )[:5]
        }
    
    def get_all_patterns(self) -> Dict[str, Dict[str, Any]]:
        """Get all error patterns."""
        return self.patterns
    
    def clear_patterns(self):
        """Clear all error patterns (for testing)."""
        self.patterns = {}
        self._save_patterns()
        print("Error patterns cleared.")