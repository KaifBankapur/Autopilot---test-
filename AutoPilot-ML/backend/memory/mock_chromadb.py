"""
Mock ChromaDB for testing when chromadb is not installed.
"""
import sys
from unittest.mock import Mock


class MockChromaClient:
    """Mock ChromaDB client for testing."""
    
    def __init__(self, *args, **kwargs):
        self.collections = {}
    
    def get_or_create_collection(self, name="projects", metadata=None):
        if name not in self.collections:
            self.collections[name] = MockCollection()
        return self.collections[name]
    
    def get_collection(self, name):
        return self.collections.get(name)
    
    def list_collections(self):
        return [{"name": name} for name in self.collections.keys()]


class MockCollection:
    """Mock collection for testing."""
    
    def __init__(self):
        self.documents = []
        self.embeddings = []
        self.metadatas = []
        self.ids = []
        self.count_val = 0
    
    def add(self, embeddings=None, documents=None, metadatas=None, ids=None):
        if documents:
            self.documents.extend(documents)
        if embeddings:
            self.embeddings.extend(embeddings)
        if metadatas:
            self.metadatas.extend(metadatas)
        if ids:
            self.ids.extend(ids)
        self.count_val += len(ids or [])
    
    def query(self, query_embeddings=None, n_results=10):
        # Return mock results
        return {
            "documents": [["Mock document 1", "Mock document 2"][:n_results]],
            "metadatas": [[{"user_request": "mock request"}][:n_results]],
            "ids": [["mock_id_1", "mock_id_2"][:n_results]],
            "distances": [[0.1, 0.2][:n_results]]
        }
    
    def count(self):
        return self.count_val
    
    def delete(self, ids=None):
        if ids:
            # Simple mock deletion
            self.count_val = max(0, self.count_val - len(ids))
        return True


# Mock the chromadb module
class MockChromaModule:
    """Mock chromadb module."""
    
    class PersistentClient(MockChromaClient):
        pass
    
    class Settings:
        def __init__(self, **kwargs):
            self.kwargs = kwargs


# Check if chromadb is actually installed
try:
    import chromadb
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    # Inject mock module
    sys.modules['chromadb'] = MockChromaModule()
    sys.modules['chromadb.config'] = MockChromaModule()