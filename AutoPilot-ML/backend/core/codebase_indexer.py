"""
Codebase Retrieval Engine for AutoPilot-ML.

Provides local RAG over the actual workspace files using:
- tree-sitter for semantic AST chunking (functions, classes, methods)
- SentenceTransformer for embedding chunks
- ChromaDB for vector storage (separate 'codebase_chunks' collection)
- SHA-256 file hashing for incremental re-indexing

This is the key module that lets the system "understand" an existing codebase
instead of generating everything from scratch.
"""
import os
import hashlib
import json
import time
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

from ..config import settings
from ..logging_config import get_logger

logger = get_logger(__name__)

# ================================================================
# AST Chunking via tree-sitter
# ================================================================

# Supported languages and their file extensions
LANGUAGE_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".jsx": "javascript",
    ".tsx": "typescript",
}

# File patterns to always skip
SKIP_PATTERNS = {
    "__pycache__", "node_modules", ".git", ".venv", "venv",
    "dist", "build", ".egg-info", ".tox", ".mypy_cache",
    ".pytest_cache", "*.pyc", "*.pyo", ".DS_Store",
}

# Maximum file size to index (500KB)
MAX_FILE_SIZE = 500_000


class CodeChunk:
    """A semantically meaningful chunk of code (function, class, or top-level block)."""

    def __init__(
        self,
        filepath: str,
        chunk_type: str,
        name: str,
        content: str,
        start_line: int,
        end_line: int,
        language: str,
    ):
        self.filepath = filepath
        self.chunk_type = chunk_type  # "function", "class", "method", "top_level"
        self.name = name
        self.content = content
        self.start_line = start_line
        self.end_line = end_line
        self.language = language

    @property
    def chunk_id(self) -> str:
        """Deterministic ID for this chunk."""
        raw = f"{self.filepath}::{self.chunk_type}::{self.name}::{self.start_line}"
        return hashlib.md5(raw.encode()).hexdigest()

    @property
    def display_name(self) -> str:
        return f"{self.filepath}::{self.name} ({self.chunk_type}, L{self.start_line}-{self.end_line})"

    def to_embedding_text(self) -> str:
        """Text representation optimized for embedding."""
        return (
            f"File: {self.filepath}\n"
            f"Type: {self.chunk_type}\n"
            f"Name: {self.name}\n"
            f"Language: {self.language}\n"
            f"Lines: {self.start_line}-{self.end_line}\n\n"
            f"{self.content}"
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "filepath": self.filepath,
            "chunk_type": self.chunk_type,
            "name": self.name,
            "content": self.content,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "language": self.language,
        }


def _chunk_python_with_treesitter(source: str, filepath: str) -> List[CodeChunk]:
    """Use tree-sitter to extract Python functions and classes."""
    chunks = []
    try:
        import tree_sitter_python as tspython
        from tree_sitter import Language, Parser

        PY_LANGUAGE = Language(tspython.language())
        parser = Parser(PY_LANGUAGE)
        tree = parser.parse(bytes(source, "utf-8"))
        root = tree.root_node

        def _extract_nodes(node, parent_name=""):
            """Recursively extract function_definition and class_definition nodes."""
            for child in node.children:
                if child.type == "function_definition":
                    name_node = child.child_by_field_name("name")
                    fn_name = name_node.text.decode("utf-8") if name_node else "anonymous"
                    full_name = f"{parent_name}.{fn_name}" if parent_name else fn_name
                    chunk_type = "method" if parent_name else "function"
                    chunks.append(CodeChunk(
                        filepath=filepath,
                        chunk_type=chunk_type,
                        name=full_name,
                        content=child.text.decode("utf-8"),
                        start_line=child.start_point[0] + 1,
                        end_line=child.end_point[0] + 1,
                        language="python",
                    ))
                elif child.type == "class_definition":
                    name_node = child.child_by_field_name("name")
                    cls_name = name_node.text.decode("utf-8") if name_node else "UnnamedClass"
                    full_name = f"{parent_name}.{cls_name}" if parent_name else cls_name
                    # Add the class header (everything before the first method)
                    body = child.child_by_field_name("body")
                    if body:
                        # Get class-level code (decorators, docstring, class vars)
                        header_end = body.start_point[0]
                        class_header = source.split("\n")[child.start_point[0]:header_end]
                        if class_header:
                            chunks.append(CodeChunk(
                                filepath=filepath,
                                chunk_type="class",
                                name=full_name,
                                content="\n".join(class_header),
                                start_line=child.start_point[0] + 1,
                                end_line=header_end + 1,
                                language="python",
                            ))
                        # Recurse into class body for methods
                        _extract_nodes(body, parent_name=full_name)
                    else:
                        chunks.append(CodeChunk(
                            filepath=filepath,
                            chunk_type="class",
                            name=full_name,
                            content=child.text.decode("utf-8"),
                            start_line=child.start_point[0] + 1,
                            end_line=child.end_point[0] + 1,
                            language="python",
                        ))
                # Recurse into other compound statements (if, for, etc.) only at module level
                elif child.type in ("if_statement", "for_statement", "while_statement", "with_statement") and not parent_name:
                    pass  # Skip control flow at module level — not meaningful chunks

        _extract_nodes(root)

    except ImportError:
        logger.warning("tree-sitter-python not installed, falling back to regex chunking.")
        chunks = _chunk_python_fallback(source, filepath)
    except Exception as e:
        logger.error("tree-sitter parsing failed, falling back to regex.", error=str(e))
        chunks = _chunk_python_fallback(source, filepath)

    # If tree-sitter found nothing (e.g., script with no functions/classes), add whole file
    if not chunks:
        chunks.append(CodeChunk(
            filepath=filepath,
            chunk_type="top_level",
            name="<module>",
            content=source[:5000],  # Cap at 5000 chars for embedding
            start_line=1,
            end_line=source.count("\n") + 1,
            language="python",
        ))

    return chunks


def _chunk_python_fallback(source: str, filepath: str) -> List[CodeChunk]:
    """Regex-based fallback for Python chunking when tree-sitter is unavailable."""
    import re
    chunks = []
    lines = source.split("\n")

    # Find function and class definitions
    pattern = re.compile(r"^(class|def|async\s+def)\s+(\w+)")
    current_start = None
    current_name = None
    current_type = None

    for i, line in enumerate(lines):
        match = pattern.match(line)
        if match:
            # Save previous chunk
            if current_start is not None:
                content = "\n".join(lines[current_start:i])
                if content.strip():
                    chunks.append(CodeChunk(
                        filepath=filepath,
                        chunk_type=current_type,
                        name=current_name,
                        content=content,
                        start_line=current_start + 1,
                        end_line=i,
                        language="python",
                    ))
            kind = match.group(1).replace("async ", "")
            current_type = "class" if kind == "class" else "function"
            current_name = match.group(2)
            current_start = i

    # Save last chunk
    if current_start is not None:
        content = "\n".join(lines[current_start:])
        if content.strip():
            chunks.append(CodeChunk(
                filepath=filepath,
                chunk_type=current_type,
                name=current_name,
                content=content,
                start_line=current_start + 1,
                end_line=len(lines),
                language="python",
            ))

    return chunks


def _chunk_javascript_with_treesitter(source: str, filepath: str) -> List[CodeChunk]:
    """Use tree-sitter to extract JavaScript/TypeScript functions and classes."""
    chunks = []
    try:
        import tree_sitter_javascript as tsjs
        from tree_sitter import Language, Parser

        JS_LANGUAGE = Language(tsjs.language())
        parser = Parser(JS_LANGUAGE)
        tree = parser.parse(bytes(source, "utf-8"))
        root = tree.root_node

        for child in root.children:
            if child.type in ("function_declaration", "export_statement"):
                target = child
                if child.type == "export_statement":
                    # Get the actual declaration inside export
                    for sub in child.children:
                        if sub.type in ("function_declaration", "class_declaration", "lexical_declaration"):
                            target = sub
                            break

                if target.type == "function_declaration":
                    name_node = target.child_by_field_name("name")
                    fn_name = name_node.text.decode("utf-8") if name_node else "anonymous"
                    chunks.append(CodeChunk(
                        filepath=filepath,
                        chunk_type="function",
                        name=fn_name,
                        content=target.text.decode("utf-8"),
                        start_line=target.start_point[0] + 1,
                        end_line=target.end_point[0] + 1,
                        language="javascript",
                    ))
                elif target.type == "class_declaration":
                    name_node = target.child_by_field_name("name")
                    cls_name = name_node.text.decode("utf-8") if name_node else "UnnamedClass"
                    chunks.append(CodeChunk(
                        filepath=filepath,
                        chunk_type="class",
                        name=cls_name,
                        content=target.text.decode("utf-8"),
                        start_line=target.start_point[0] + 1,
                        end_line=target.end_point[0] + 1,
                        language="javascript",
                    ))
                elif target.type == "lexical_declaration":
                    # Arrow functions: const foo = () => {}
                    for decl in target.children:
                        if decl.type == "variable_declarator":
                            name_node = decl.child_by_field_name("name")
                            value_node = decl.child_by_field_name("value")
                            if name_node and value_node and value_node.type == "arrow_function":
                                fn_name = name_node.text.decode("utf-8")
                                chunks.append(CodeChunk(
                                    filepath=filepath,
                                    chunk_type="function",
                                    name=fn_name,
                                    content=target.text.decode("utf-8"),
                                    start_line=target.start_point[0] + 1,
                                    end_line=target.end_point[0] + 1,
                                    language="javascript",
                                ))

            elif child.type == "class_declaration":
                name_node = child.child_by_field_name("name")
                cls_name = name_node.text.decode("utf-8") if name_node else "UnnamedClass"
                chunks.append(CodeChunk(
                    filepath=filepath,
                    chunk_type="class",
                    name=cls_name,
                    content=child.text.decode("utf-8"),
                    start_line=child.start_point[0] + 1,
                    end_line=child.end_point[0] + 1,
                    language="javascript",
                ))

    except ImportError:
        logger.warning("tree-sitter-javascript not installed, falling back to whole-file chunk.")
        chunks.append(CodeChunk(
            filepath=filepath,
            chunk_type="top_level",
            name="<module>",
            content=source[:5000],
            start_line=1,
            end_line=source.count("\n") + 1,
            language="javascript",
        ))
    except Exception as e:
        logger.error("tree-sitter JS parsing failed.", error=str(e))
        chunks.append(CodeChunk(
            filepath=filepath,
            chunk_type="top_level",
            name="<module>",
            content=source[:5000],
            start_line=1,
            end_line=source.count("\n") + 1,
            language="javascript",
        ))

    return chunks


def chunk_file(filepath: str, source: str) -> List[CodeChunk]:
    """Route a file to the appropriate language chunker."""
    ext = Path(filepath).suffix.lower()
    lang = LANGUAGE_MAP.get(ext)

    if lang == "python":
        return _chunk_python_with_treesitter(source, filepath)
    elif lang in ("javascript", "typescript"):
        return _chunk_javascript_with_treesitter(source, filepath)
    else:
        # Unsupported language — store as a single top-level chunk
        return [CodeChunk(
            filepath=filepath,
            chunk_type="top_level",
            name="<module>",
            content=source[:5000],
            start_line=1,
            end_line=source.count("\n") + 1,
            language=ext.lstrip(".") or "text",
        )]


# ================================================================
# File Hash Index — Incremental Re-indexing
# ================================================================

def _compute_file_hash(filepath: str) -> str:
    """Compute SHA-256 hash of a file's contents."""
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        for block in iter(lambda: f.read(8192), b""):
            hasher.update(block)
    return hasher.hexdigest()


def _should_skip(path: str) -> bool:
    """Check if a path should be skipped during indexing."""
    parts = Path(path).parts
    for part in parts:
        if part in SKIP_PATTERNS:
            return True
        # Check glob patterns
        for pattern in SKIP_PATTERNS:
            if "*" in pattern and Path(part).match(pattern):
                return True
    return False


def _collect_indexable_files(root_dir: str) -> List[str]:
    """Walk the directory and collect files that should be indexed."""
    files = []
    for dirpath, dirnames, filenames in os.walk(root_dir):
        # Prune directories in-place
        dirnames[:] = [d for d in dirnames if d not in SKIP_PATTERNS]

        for fname in filenames:
            full_path = os.path.join(dirpath, fname)
            rel_path = os.path.relpath(full_path, root_dir)

            if _should_skip(rel_path):
                continue

            ext = Path(fname).suffix.lower()
            if ext not in LANGUAGE_MAP:
                continue

            # Skip large files
            try:
                if os.path.getsize(full_path) > MAX_FILE_SIZE:
                    continue
            except OSError:
                continue

            files.append(full_path)

    return files


# ================================================================
# Codebase Indexer — Main Class
# ================================================================

class CodebaseIndexer:
    """
    Indexes a workspace for semantic code retrieval.

    Uses tree-sitter for AST chunking, SentenceTransformers for embeddings,
    and ChromaDB for vector storage. Supports incremental re-indexing via
    file-hash diffing.
    """

    HASH_INDEX_FILENAME = ".codebase_hashes.json"
    COLLECTION_NAME = "codebase_chunks"

    def __init__(self, workspace_root: str = None):
        self.workspace_root = workspace_root or settings.PROJECT_ROOT
        self._hash_index_path = os.path.join(
            settings.CHROMA_DB_PATH, self.HASH_INDEX_FILENAME
        )
        self._model = None  # Lazy-loaded
        self._collection = None  # Lazy-loaded
        self._client = None

    def _get_model(self):
        """Lazy-load the sentence transformer model.
        
        Tries to reuse the model from vector_memory singleton first to avoid
        loading two copies (saves ~500MB RAM on 8GB systems).
        Falls back gracefully if the model can't load (e.g., offline, not cached).
        """
        if self._model is None:
            # Try to reuse the already-loaded model from VectorMemory
            try:
                from ..memory.vector_memory import vector_memory
                if hasattr(vector_memory, 'model') and vector_memory.model is not None:
                    self._model = vector_memory.model
                    logger.info("CodebaseIndexer: Reusing embedding model from VectorMemory (saves RAM).")
                    return self._model
            except Exception:
                pass  # VectorMemory not available, load our own
            
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer("all-MiniLM-L6-v2", device='cpu')
                logger.info("CodebaseIndexer: Loaded embedding model on CPU.")
            except Exception as e:
                logger.warning(
                    "CodebaseIndexer: Failed to load embedding model. "
                    "Codebase indexing will be disabled.",
                    error=str(e),
                )
                return None
        return self._model

    def _get_collection(self):
        """Lazy-load the ChromaDB collection.
        
        Falls back gracefully if ChromaDB can't connect.
        """
        if self._collection is None:
            try:
                import chromadb
                from chromadb.config import Settings as ChromaSettings
                os.makedirs(settings.CHROMA_DB_PATH, exist_ok=True)
                self._client = chromadb.PersistentClient(
                    path=settings.CHROMA_DB_PATH,
                    settings=ChromaSettings(allow_reset=True),
                )
                self._collection = self._client.get_or_create_collection(
                    name=self.COLLECTION_NAME,
                    metadata={"hnsw:space": "cosine"},
                )
                logger.info("CodebaseIndexer: ChromaDB collection ready.", collection=self.COLLECTION_NAME)
            except Exception as e:
                logger.warning(
                    "CodebaseIndexer: Failed to connect to ChromaDB. "
                    "Codebase indexing will be disabled.",
                    error=str(e),
                )
                return None
        return self._collection

    # --- Hash Index Persistence ---

    def _load_hash_index(self) -> Dict[str, str]:
        """Load the persisted {filepath: sha256} index from disk."""
        if os.path.exists(self._hash_index_path):
            try:
                with open(self._hash_index_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {}
        return {}

    def _save_hash_index(self, index: Dict[str, str]) -> None:
        """Persist the hash index to disk."""
        os.makedirs(os.path.dirname(self._hash_index_path), exist_ok=True)
        with open(self._hash_index_path, "w", encoding="utf-8") as f:
            json.dump(index, f, indent=2)

    # --- Core Indexing ---

    def index_workspace(self, force_reindex: bool = False) -> Dict[str, Any]:
        """
        Index (or re-index) all supported files in the workspace.

        Uses file-hash diffing to only re-embed files that changed since
        the last index run. Pass force_reindex=True to rebuild everything.

        Returns stats about the indexing operation.
        """
        start_time = time.time()
        old_hashes = {} if force_reindex else self._load_hash_index()
        new_hashes = {}

        files = _collect_indexable_files(self.workspace_root)
        stats = {
            "total_files": len(files),
            "files_changed": 0,
            "files_unchanged": 0,
            "files_deleted": 0,
            "chunks_indexed": 0,
            "errors": 0,
        }

        collection = self._get_collection()
        model = self._get_model()
        
        # Graceful degradation: if model or collection unavailable, skip indexing
        if model is None or collection is None:
            logger.warning("CodebaseIndexer: Model or ChromaDB unavailable. Skipping indexing.")
            return {
                "total_files": len(files),
                "files_changed": 0,
                "files_unchanged": 0,
                "files_deleted": 0,
                "chunks_indexed": 0,
                "errors": 0,
                "skipped": True,
                "reason": "Embedding model or ChromaDB unavailable",
                "duration_seconds": 0,
            }

        # Track which files still exist for deletion detection
        current_file_set = set()

        for fpath in files:
            rel_path = os.path.relpath(fpath, self.workspace_root)
            current_file_set.add(rel_path)

            try:
                new_hash = _compute_file_hash(fpath)
                new_hashes[rel_path] = new_hash

                # Skip if unchanged
                if old_hashes.get(rel_path) == new_hash:
                    stats["files_unchanged"] += 1
                    continue

                stats["files_changed"] += 1

                # Read and chunk the file
                with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                    source = f.read()

                chunks = chunk_file(rel_path, source)

                if not chunks:
                    continue

                # Delete old chunks for this file before inserting new ones
                try:
                    existing = collection.get(where={"filepath": rel_path})
                    if existing and existing["ids"]:
                        collection.delete(ids=existing["ids"])
                except Exception:
                    pass  # Collection might be empty

                # Embed and store
                texts = [c.to_embedding_text() for c in chunks]
                embeddings = model.encode(texts).tolist()

                collection.add(
                    ids=[c.chunk_id for c in chunks],
                    embeddings=embeddings,
                    documents=texts,
                    metadatas=[{
                        "filepath": c.filepath,
                        "chunk_type": c.chunk_type,
                        "name": c.name,
                        "start_line": c.start_line,
                        "end_line": c.end_line,
                        "language": c.language,
                    } for c in chunks],
                )
                stats["chunks_indexed"] += len(chunks)

            except Exception as e:
                stats["errors"] += 1
                logger.error("Failed to index file", filepath=rel_path, error=str(e))

        # Detect deleted files and remove their chunks
        deleted_files = set(old_hashes.keys()) - current_file_set
        for del_file in deleted_files:
            try:
                existing = collection.get(where={"filepath": del_file})
                if existing and existing["ids"]:
                    collection.delete(ids=existing["ids"])
                stats["files_deleted"] += 1
            except Exception:
                pass

        # Save updated hash index
        self._save_hash_index(new_hashes)

        duration = time.time() - start_time
        stats["duration_seconds"] = round(duration, 2)

        logger.info(
            "Codebase indexing complete.",
            files_changed=stats["files_changed"],
            chunks_indexed=stats["chunks_indexed"],
            duration=f"{duration:.2f}s",
        )
        return stats

    # --- Retrieval ---

    def retrieve_relevant_chunks(
        self,
        query: str,
        top_k: int = 10,
        include_files: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve the most relevant code chunks for a given query.

        Args:
            query: Natural language description of what we're looking for.
            top_k: Number of chunks to retrieve.
            include_files: Additional filepaths to always include (e.g., open files).

        Returns:
            List of chunk dicts with content, metadata, and similarity score.
        """
        collection = self._get_collection()
        model = self._get_model()

        # Graceful degradation
        if model is None or collection is None:
            logger.info("CodebaseIndexer: Model or ChromaDB unavailable. No context available.")
            return []

        count = collection.count()
        if count == 0:
            logger.info("Codebase index is empty. Run index_workspace() first.")
            return []

        actual_k = min(top_k, count)
        query_embedding = model.encode(query).tolist()

        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=actual_k,
        )

        chunks = []
        seen_ids = set()

        if results and results.get("ids") and results["ids"]:
            for i in range(len(results["ids"][0])):
                chunk_id = results["ids"][0][i]
                if chunk_id in seen_ids:
                    continue
                seen_ids.add(chunk_id)

                doc = results["documents"][0][i]
                meta = results["metadatas"][0][i] if results.get("metadatas") else {}
                distance = results["distances"][0][i] if results.get("distances") else 0.0

                chunks.append({
                    "id": chunk_id,
                    "content": doc,
                    "filepath": meta.get("filepath", ""),
                    "chunk_type": meta.get("chunk_type", ""),
                    "name": meta.get("name", ""),
                    "start_line": meta.get("start_line", 0),
                    "end_line": meta.get("end_line", 0),
                    "language": meta.get("language", ""),
                    "similarity_score": round(1.0 - distance, 4),
                })

        # Always include chunks from specified files (e.g., currently open files)
        if include_files:
            for fpath in include_files:
                rel_path = os.path.relpath(fpath, self.workspace_root) if os.path.isabs(fpath) else fpath
                try:
                    existing = collection.get(where={"filepath": rel_path})
                    if existing and existing["ids"]:
                        for i, cid in enumerate(existing["ids"]):
                            if cid not in seen_ids:
                                seen_ids.add(cid)
                                meta = existing["metadatas"][i] if existing.get("metadatas") else {}
                                chunks.append({
                                    "id": cid,
                                    "content": existing["documents"][i],
                                    "filepath": meta.get("filepath", rel_path),
                                    "chunk_type": meta.get("chunk_type", ""),
                                    "name": meta.get("name", ""),
                                    "start_line": meta.get("start_line", 0),
                                    "end_line": meta.get("end_line", 0),
                                    "language": meta.get("language", ""),
                                    "similarity_score": 1.0,  # Pinned files always max relevance
                                })
                except Exception as e:
                    logger.warning("Failed to include file chunks", filepath=rel_path, error=str(e))

        # Sort by similarity (pinned files first, then by score)
        chunks.sort(key=lambda x: x["similarity_score"], reverse=True)
        return chunks

    def get_context_for_task(
        self,
        task_description: str,
        open_files: Optional[List[str]] = None,
        recent_files: Optional[List[str]] = None,
        max_chunks: int = 15,
        max_context_chars: int = 12000,
    ) -> str:
        """
        Build a context string for an agent's prompt from relevant codebase chunks.

        This is the main entry point for agents that need codebase context.
        It combines:
        1. Semantically relevant chunks (via embedding similarity)
        2. Chunks from currently open files (always included)
        3. Chunks from recently edited files (always included)

        Args:
            task_description: What the agent is trying to do.
            open_files: List of currently open file paths.
            recent_files: List of recently modified file paths.
            max_chunks: Maximum number of chunks to include.
            max_context_chars: Maximum total characters in the context string.

        Returns:
            Formatted context string ready to be inserted into a prompt.
        """
        include_files = list(set((open_files or []) + (recent_files or [])))

        chunks = self.retrieve_relevant_chunks(
            query=task_description,
            top_k=max_chunks,
            include_files=include_files,
        )

        if not chunks:
            return "No codebase context available. This appears to be a new project."

        # Build context string with character budget
        context_parts = ["=== RELEVANT CODEBASE CONTEXT ===\n"]
        total_chars = len(context_parts[0])

        for chunk in chunks[:max_chunks]:
            entry = (
                f"\n--- {chunk['filepath']} :: {chunk['name']} "
                f"({chunk['chunk_type']}, L{chunk['start_line']}-{chunk['end_line']}) "
                f"[relevance: {chunk['similarity_score']:.2f}] ---\n"
                f"{chunk['content']}\n"
            )
            if total_chars + len(entry) > max_context_chars:
                break
            context_parts.append(entry)
            total_chars += len(entry)

        context_parts.append("\n=== END CODEBASE CONTEXT ===")
        return "\n".join(context_parts)

    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about the current index."""
        try:
            collection = self._get_collection()
            count = collection.count()
            hashes = self._load_hash_index()
            return {
                "total_chunks": count,
                "total_files_indexed": len(hashes),
                "workspace_root": self.workspace_root,
                "collection_name": self.COLLECTION_NAME,
            }
        except Exception as e:
            return {"error": str(e)}


# ================================================================
# Singleton instance
# ================================================================

codebase_indexer = CodebaseIndexer()
