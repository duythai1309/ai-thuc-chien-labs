"""
Task 5 — Semantic Search Module.

Viết module tìm kiếm ngữ nghĩa (dense retrieval) trên vector store.

Yêu cầu:
    - Input: query string + top_k
    - Output: danh sách chunks có score, sorted descending
    - Phải tương thích với embedding model và vector store ở Task 4
"""

import pickle
from pathlib import Path
import numpy as np
from sentence_transformers import SentenceTransformer

VECTOR_STORE_PATH = Path(__file__).parent.parent / "data" / "vector_store.pkl"
EMBEDDING_MODEL = "BAAI/bge-m3"

_MODEL = None
_CHUNKS = None


def get_model():
    """Cache embedding model để tránh load lại nhiều lần."""
    global _MODEL
    if _MODEL is None:
        print(f"Loading embedding model: {EMBEDDING_MODEL}...")
        _MODEL = SentenceTransformer(EMBEDDING_MODEL)
    return _MODEL


def get_chunks():
    """Cache loaded chunks từ pickle store."""
    global _CHUNKS
    if _CHUNKS is None:
        if not VECTOR_STORE_PATH.exists():
            print(f"⚠ Không tìm thấy vector store tại: {VECTOR_STORE_PATH}")
            return []
        with open(VECTOR_STORE_PATH, "rb") as f:
            _CHUNKS = pickle.load(f)
    return _CHUNKS


def semantic_search(query: str, top_k: int = 10) -> list[dict]:
    """
    Tìm kiếm ngữ nghĩa sử dụng vector similarity (cosine similarity).

    Args:
        query: Câu truy vấn
        top_k: Số lượng kết quả tối đa

    Returns:
        List of {
            'content': str,      # Nội dung chunk
            'score': float,      # Cosine similarity score
            'metadata': dict     # source, doc_type, chunk_index
        }
        Sorted by score descending.
    """
    chunks = get_chunks()
    if not chunks:
        return []

    # 1. Embed query
    model = get_model()
    query_emb = np.array(model.encode(query))

    # 2. Extract embeddings và tính cosine similarity bằng numpy
    chunk_embs = np.array([c["embedding"] for c in chunks])
    
    dot_products = np.dot(chunk_embs, query_emb)
    norms_chunks = np.linalg.norm(chunk_embs, axis=1)
    norm_query = np.linalg.norm(query_emb)
    
    # Chia tránh ZeroDivision
    norms_chunks[norms_chunks == 0] = 1e-9
    if norm_query == 0:
        norm_query = 1e-9
        
    scores = dot_products / (norms_chunks * norm_query)

    # 3. Sắp xếp giảm dần và lấy top_k
    top_indices = np.argsort(scores)[::-1][:top_k]

    results = []
    for idx in top_indices:
        results.append({
            "content": chunks[idx]["content"],
            "score": float(scores[idx]),
            "metadata": chunks[idx]["metadata"]
        })
        
    return results


if __name__ == "__main__":
    # Test
    results = semantic_search("hình phạt cho tội tàng trữ ma tuý", top_k=5)
    for r in results:
        print(f"[{r['score']:.3f}] {r['content'][:100]}...")
