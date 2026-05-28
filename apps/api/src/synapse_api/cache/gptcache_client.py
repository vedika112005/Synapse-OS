import os
from pathlib import Path

# Path where cache files will be stored (project root / data / cache)
CACHE_DATA_PATH = str(Path(__file__).resolve().parents[5] / "data" / "cache")

# BAAI/bge-small-en embedding dimension
EMBEDDING_DIM = 384

# Optional: only use gptcache if embedding backend is available (Huggingface name varies by gptcache version)
_cache_ready = False
_cache = None

def _init_embedding():
    try:
        from gptcache.embedding import Huggingface
        return Huggingface(model="BAAI/bge-small-en")
    except ImportError:
        try:
            from gptcache.embedding.huggingface import Huggingface
            return Huggingface(model="BAAI/bge-small-en")
        except ImportError:
            return None

def init_gptcache():
    """
    Initialize GPTCache semantic cache. No-op if gptcache or embedding backend is unavailable.
    """
    global _cache_ready, _cache
    if _cache_ready:
        return
    try:
        from gptcache import cache
        from gptcache.manager.factory import manager_factory
        from gptcache.processor.pre import get_prompt
        from gptcache.similarity_evaluation.distance import SearchDistanceEvaluation

        hf_embedding = _init_embedding()
        if hf_embedding is None:
            return

        os.makedirs(CACHE_DATA_PATH, exist_ok=True)
        cache.init(
            embedding_func=hf_embedding.to_embeddings,
            pre_embedding_func=get_prompt,
            data_manager=manager_factory(
                "sqlite,faiss",
                vector_params={"dimension": EMBEDDING_DIM},
                data_dir=CACHE_DATA_PATH
            ),
            similarity_evaluation=SearchDistanceEvaluation(),
        )
        _cache = cache
        _cache_ready = True
    except Exception:
        _cache_ready = False
        _cache = None


def get_cached_answer(query: str):
    """
    Retrieve cached answer if a similar query exists. Returns None if cache is disabled.
    """
    if not _cache_ready or _cache is None:
        return None
    try:
        return _cache.get(query)
    except Exception:
        return None


def set_cached_answer(query: str, answer: str):
    """
    Store query and answer in semantic cache. No-op if cache is disabled.
    """
    if not _cache_ready or _cache is None:
        return
    try:
        _cache.import_data(
            questions=[query],
            answers=[answer]
        )
    except Exception:
        pass