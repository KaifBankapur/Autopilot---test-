"""
Vector Memory Module for AutoPilot-ML.

Stores and retrieves project embeddings using ChromaDB.
"""
import os
import json
import time
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

from ..config import settings
from ..logging_config import get_logger
from ..exceptions import MemoryConnectionError, MemoryStoreError, MemoryQueryError

logger = get_logger(__name__)

class VectorMemory:
    """Vector memory that stores project embeddings and metadata."""
    
    def __init__(self, persist_directory: Optional[str] = None):
        """
        Initialize ChromaDB client and sentence transformer model.
        """
        self.persist_directory = persist_directory or settings.CHROMA_DB_PATH
        os.makedirs(self.persist_directory, exist_ok=True)
        
        self.client = None
        self._collections = {}
        
        logger.info("Vector Memory initialized. Model will load lazily on CPU to save VRAM.")
        self._model = None
        self._reconnect()
        
    @property
    def model(self):
        """Lazy load the sentence transformer model on CPU to avoid VRAM OOM."""
        if self._model is None:
            logger.info("Loading embedding model on CPU (this may take a moment)...")
            self._model = SentenceTransformer('all-MiniLM-L6-v2', device='cpu')
        return self._model
        
    def _reconnect(self):
        """Attempt to connect or reconnect to ChromaDB."""
        try:
            self.client = chromadb.PersistentClient(
                path=self.persist_directory,
                settings=Settings(allow_reset=True)
            )
            logger.info("Successfully connected to ChromaDB.", directory=self.persist_directory)
        except Exception as e:
            logger.error("Failed to connect to ChromaDB", error=str(e))
            raise MemoryConnectionError(details={"original_error": str(e)})

    def get_collection(self, namespace: str = "default"):
        """Get or create a collection for a specific namespace."""
        if not self.client:
            self._reconnect()
            
        if namespace not in self._collections:
            collection_name = f"projects_{namespace}"
            self._collections[namespace] = self.client.get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"}
            )
        return self._collections[namespace]

    def is_healthy(self) -> bool:
        """Check if memory is healthy."""
        try:
            if not self.client:
                return False
            self.client.heartbeat()
            return True
        except Exception:
            return False

    def get_stats(self, namespace: str = "default") -> Dict[str, Any]:
        """Get stats about the memory."""
        try:
            collection = self.get_collection(namespace)
            count = collection.count() if collection else 0
            return {
                "healthy": self.is_healthy(),
                "project_count": count,
                "persist_directory": self.persist_directory,
                "namespace": namespace
            }
        except Exception as e:
            logger.warning("Failed to get memory stats", error=str(e))
            return {"healthy": False, "project_count": 0, "error": str(e), "namespace": namespace}

    def store_project(self, user_request: str, plan: Dict[str, Any], 
                      generated_code: Optional[str] = None,
                      metadata: Optional[Dict[str, Any]] = None,
                      success: bool = True,
                      namespace: str = "default") -> str:
        """Store a project in vector memory."""
        try:
            # Generate embedding
            embedding = self.model.encode(user_request).tolist()
            
            document = {
                "user_request": user_request,
                "plan": json.dumps(plan),
                "generated_code": generated_code or "",
                "metadata": json.dumps(metadata or {}),
                "success": success
            }
            
            import hashlib
            doc_id = hashlib.md5(user_request.encode()).hexdigest()
            
            collection = self.get_collection(namespace)
                
            collection.add(
                embeddings=[embedding],
                documents=[json.dumps(document)],
                metadatas=[{"user_request": user_request, "success": success}],
                ids=[doc_id]
            )
            logger.info("Stored project in memory", doc_id=doc_id, namespace=namespace)
            return doc_id
        except Exception as e:
            logger.error("Error storing project in memory", error=str(e))
            raise MemoryStoreError(details={"original_error": str(e)})
    
    def retrieve_similar(self, user_request: str, n_results: int = 3, namespace: str = "default") -> List[Dict[str, Any]]:
        """Retrieve similar projects based on user request."""
        try:
            collection = self.get_collection(namespace)
                
            count = collection.count()
            if count == 0:
                logger.info("Collection empty, returning no results.", namespace=namespace)
                return []
                
            actual_n = min(n_results, count)
            
            query_embedding = self.model.encode(user_request).tolist()
            
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=actual_n,
                where={"success": True}
            )
            
            similar_projects = []
            if results and results.get('ids') and results['ids']:
                for i in range(len(results['ids'][0])):
                    doc_id = results['ids'][0][i]
                    document_str = results['documents'][0][i]
                    distance = results['distances'][0][i] if 'distances' in results and results['distances'] else 0.0
                    
                    try:
                        document = json.loads(document_str)
                    except json.JSONDecodeError:
                        document = {"user_request": "Unknown", "plan": "{}"}
                    
                    # Apply basic time decay if timestamp exists
                    metadata_dict = json.loads(document.get("metadata", "{}"))
                    similarity_score = 1.0 - distance
                    
                    # Optional: decay score for older projects
                    if "timestamp" in metadata_dict:
                        age_days = (time.time() - metadata_dict["timestamp"]) / (24 * 3600)
                        decay_factor = max(0.5, 1.0 - (age_days * 0.01)) # 1% decay per day, max 50% penalty
                        similarity_score *= decay_factor
                    
                    similar_projects.append({
                        "id": doc_id,
                        "user_request": document.get("user_request", ""),
                        "plan": json.loads(document.get("plan", "{}")),
                        "generated_code": document.get("generated_code", ""),
                        "metadata": metadata_dict,
                        "similarity_score": similarity_score
                    })
                    
            # Re-sort by final decayed score
            similar_projects.sort(key=lambda x: x["similarity_score"], reverse=True)
            return similar_projects
        except Exception as e:
            logger.error("Error retrieving from memory", error=str(e))
            raise MemoryQueryError(details={"original_error": str(e)})
    
    def clear_memory(self, namespace: str = "default"):
        """Safe delete all items (for testing)."""
        try:
            collection = self.get_collection(namespace)
            count = collection.count()
            if count > 0:
                results = collection.get()
                if results and results.get("ids"):
                    collection.delete(ids=results["ids"])
            logger.info("Cleared memory successfully.", namespace=namespace)
        except Exception as e:
            logger.error("Error clearing memory", error=str(e))
            self._reconnect()
        
    def get_all_projects(self, namespace: str = "default") -> List[Dict[str, Any]]:
        """Retrieve all stored projects."""
        try:
            collection = self.get_collection(namespace)
            results = collection.get()
            projects = []
            if results and results.get('ids'):
                for i in range(len(results['ids'])):
                    doc_id = results['ids'][i]
                    document_str = results['documents'][i]
                    try:
                        document = json.loads(document_str)
                    except json.JSONDecodeError:
                        document = {"user_request": "Unknown", "plan": "{}"}
                    projects.append({
                        "id": doc_id,
                        "user_request": document.get("user_request", ""),
                        "plan": json.loads(document.get("plan", "{}")),
                        "generated_code": document.get("generated_code", ""),
                        "metadata": json.loads(document.get("metadata", "{}"))
                    })
            return projects
        except Exception as e:
            logger.error("Error getting all projects", error=str(e))
            return []

# Singleton instance
vector_memory = VectorMemory()