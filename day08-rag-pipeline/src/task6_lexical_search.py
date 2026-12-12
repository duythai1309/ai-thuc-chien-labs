"""
Task 6 — Lexical Search Module (BM25).

Mặc định sử dụng BM25. Nếu dùng phương pháp khác (TF-IDF, Elasticsearch,
Weaviate BM25 built-in), hãy giải thích cơ chế trong buổi demo → +5 bonus.

Cài đặt:
    pip install rank-bm25
"""

import pickle
from pathlib import Path
import numpy as np
from rank_bm25 import BM25Okapi

VECTOR_STORE_PATH = Path(__file__).parent.parent / "data" / "vector_store.pkl"

CORPUS = []
_BM25 = None


def get_corpus_and_bm25():
    """Tải corpus từ vector store pickle và xây dựng BM25 index."""
    global CORPUS, _BM25
    if not CORPUS:
        if not VECTOR_STORE_PATH.exists():
            print(f"⚠ Không tìm thấy vector store tại: {VECTOR_STORE_PATH}")
            return [], None
        
        with open(VECTOR_STORE_PATH, "rb") as f:
            CORPUS.extend(pickle.load(f))
            
        # Tokenize tiếng Việt cơ bản bằng cách split() sau khi viết thường
        tokenized_corpus = [doc["content"].lower().split() for doc in CORPUS]
        _BM25 = BM25Okapi(tokenized_corpus)
        
    return CORPUS, _BM25


def build_bm25_index(corpus: list[dict]):
    """
    Xây dựng BM25 index từ corpus.

    Args:
        corpus: List of {'content': str, 'metadata': dict}
    """
    tokenized_corpus = [doc["content"].lower().split() for doc in corpus]
    return BM25Okapi(tokenized_corpus)


def lexical_search(query: str, top_k: int = 10) -> list[dict]:
    """
    Tìm kiếm từ khóa sử dụng BM25.

    Args:
        query: Câu truy vấn
        top_k: Số lượng kết quả tối đa

    Returns:
        List of {
            'content': str,
            'score': float,      # BM25 score
            'metadata': dict
        }
        Sorted by score descending.
    """
    corpus, bm25 = get_corpus_and_bm25()
    if not corpus or bm25 is None:
        return []

    tokenized_query = query.lower().split()
    scores = bm25.get_scores(tokenized_query)

    # Lấy top_k kết quả có điểm cao nhất
    top_indices = np.argsort(scores)[::-1][:top_k]

    results = []
    for idx in top_indices:
        # Nhận cả kết quả có score = 0 nếu không có kết quả nào tốt hơn,
        # nhưng thường chỉ cần score > 0. Bộ test yêu cầu trả về list đúng format.
        results.append({
            "content": corpus[idx]["content"],
            "score": float(scores[idx]),
            "metadata": corpus[idx]["metadata"]
        })
        
    return results


if __name__ == "__main__":
    # Test
    results = lexical_search("Điều 248 tàng trữ trái phép chất ma tuý", top_k=5)
    for r in results:
        print(f"[{r['score']:.3f}] {r['content'][:100]}...")
