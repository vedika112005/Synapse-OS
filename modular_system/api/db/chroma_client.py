import chromadb
from chromadb.utils import embedding_functions
from typing import List, Dict, Any
import os
import uuid

# Configuration — resolve project root from this file's location
# __file__ is apps/api/src/synapse_api/db/chroma_client.py  →  5 levels up = project root
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", ".."))
CHROMA_DATA_PATH = os.path.join(_PROJECT_ROOT, "data", "chroma")
COLLECTION_NAME = "synapse_knowledge"

# Use sentence-transformers for local embeddings
# BAAI/bge-small-en is high-performance and lightweight
_bge_ef = None

def get_bge_ef():
    """Lazy-load the embedding function to prevent module-level crashes."""
    global _bge_ef
    if _bge_ef is None:
        _bge_ef = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="BAAI/bge-small-en"
        )
    return _bge_ef

def get_chroma_client():
    """Initializes and returns a ChromaDB persistent client."""
    # Ensure directory exists
    os.makedirs(os.path.abspath(CHROMA_DATA_PATH), exist_ok=True)
    return chromadb.PersistentClient(path=os.path.abspath(CHROMA_DATA_PATH))

def get_collection():
    """Returns the synapse_knowledge collection with the BGE embedding function."""
    client = get_chroma_client()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=get_bge_ef()
    )

def upsert_document_chunks(chunks: List[str], metadatas: List[Dict[str, Any]]):
    """
    Upserts document chunks with full SynapseOS Golden Rule metadata.
    
    Metadata Requirements:
    - document_id
    - file_name
    - drive_link
    - role_required (admin | engineering | general)
    - last_modified_utc (ISO 8601)
    - effective_date (ISO 8601 | None)
    - timestamp_resolved (ISO 8601 - Priority: effective_date > last_modified_utc)
    - document_type (policy | meeting_transcript | guideline | email | memo)
    """
    collection = get_collection()
    
    # Generate unique IDs for chunks if not provided
    ids = [str(uuid.uuid4()) for _ in chunks]
    
    collection.upsert(
        ids=ids,
        documents=chunks,
        metadatas=metadatas
    )
    return ids

def query_collection(query_text: str, role: str, n_results: int = 5):
    """
    Queries the collection and filters by role_required (RBAC).
    Tiered ACCESS:
    - Viewer: Only 'general'
    - Employee: 'general' + 'user'
    - Admin/Super Admin: ALL
    """
    collection = get_collection()
    
    search_role = role.lower()
    where_filter = {}
    
    # ── RBAC Tiers ──
    if search_role == "viewer":
        where_filter = {"role_required": "general"}
    elif search_role in ["employee", "user", "manager"]:
        where_filter = {"role_required": {"$in": ["general", "user"]}}
    elif search_role in ["admin", "super_admin"]:
        # No filter = access to everything
        where_filter = {}
    else:
        # Unknown roles default to general
        where_filter = {"role_required": "general"}
    
    query_params = {
        "query_texts": [query_text],
        "n_results": n_results
    }
    if where_filter:
        query_params["where"] = where_filter
        
    results = collection.query(**query_params)
    return results
