"""
Task 7 — Reranking Module.

Chọn 1 trong các phương pháp:
    - Cross-encoder reranker: Jina Reranker v2 (multilingual) hoặc Qwen3-Reranker
    - MMR (Maximal Marginal Relevance): tự implement
    - RRF (Reciprocal Rank Fusion): tự implement
"""

import os
import requests
import numpy as np
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

JINA_API_KEY = os.getenv("JINA_API_KEY", "")


def get_embedding_model():
    """Lấy embedding model đã load từ task 5 để tránh download mô hình mới."""
    try:
        from .task5_semantic_search import get_model
        return get_model()
    except Exception:
        # Fallback local import if running directly
        try:
            from task5_semantic_search import get_model
            return get_model()
        except Exception:
            return None


def cosine_sim(a, b):
    """Tính cosine similarity giữa hai vector numpy."""
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def rerank_cross_encoder(
    query: str, candidates: list[dict], top_k: int = 5
) -> list[dict]:
    """
    Rerank candidates sử dụng cross-encoder model (Jina API) hoặc 
    tính toán lại độ tương đồng vector bằng bge-m3 đã tải để tránh download thêm.

    Args:
        query: Câu truy vấn
        candidates: List of {'content': str, 'score': float, 'metadata': dict}
        top_k: Số lượng kết quả sau rerank

    Returns:
        List of top_k candidates, re-scored và sorted by rerank_score descending.
    """
    if not candidates:
        return []

    # Option A: Sử dụng Jina Reranker nếu có API key
    if JINA_API_KEY:
        print("Using Jina Reranker API...")
        try:
            response = requests.post(
                "https://api.jina.ai/v1/rerank",
                headers={"Authorization": f"Bearer {JINA_API_KEY}"},
                json={
                    "model": "jina-reranker-v2-base-multilingual",
                    "query": query,
                    "documents": [c["content"] for c in candidates],
                    "top_n": top_k
                },
                timeout=15
            )
            if response.status_code == 200:
                reranked = response.json()["results"]
                return [
                    {**candidates[r["index"]], "score": float(r["relevance_score"])}
                    for r in reranked
                ]
        except Exception as e:
            print(f"Jina Reranker API error: {e}. Falling back to vector similarity reranking...")

    # Option B: Fallback dùng mô hình bge-m3 đã tải để tính cosine similarity của query & candidates
    print("Using local embedding model similarity for rerank...")
    model = get_embedding_model()
    if model is None:
        # Nếu không load được model, trả về danh sách hiện tại xếp theo score cũ
        sorted_candidates = sorted(candidates, key=lambda x: x.get("score", 0), reverse=True)
        return sorted_candidates[:top_k]

    query_emb = np.array(model.encode(query))
    scored_candidates = []
    
    for item in candidates:
        # Check xem item đã có sẵn embedding hay chưa, nếu chưa thì sinh ra
        if "embedding" in item:
            item_emb = np.array(item["embedding"])
        else:
            item_emb = np.array(model.encode(item["content"]))
            
        score = cosine_sim(query_emb, item_emb)
        scored_candidates.append({**item, "score": score})

    scored_candidates.sort(key=lambda x: x["score"], reverse=True)
    return scored_candidates[:top_k]


def rerank_mmr(
    query_embedding: list[float],
    candidates: list[dict],
    top_k: int = 5,
    lambda_param: float = 0.7,
) -> list[dict]:
    """
    Maximal Marginal Relevance — chọn candidates vừa relevant vừa diverse.

    MMR = λ * sim(query, doc) - (1-λ) * max(sim(doc, selected_docs))
    """
    if not candidates:
        return []

    model = get_embedding_model()
    # Sinh embedding nếu chưa có
    for c in candidates:
        if "embedding" not in c:
            if model:
                c["embedding"] = model.encode(c["content"]).tolist()
            else:
                c["embedding"] = [0.0] * 1024

    selected = []
    remaining = list(range(len(candidates)))
    q_emb = np.array(query_embedding)

    for _ in range(min(top_k, len(candidates))):
        best_idx = None
        best_score = float('-inf')

        for idx in remaining:
            c_emb = np.array(candidates[idx]["embedding"])
            relevance = cosine_sim(q_emb, c_emb)

            max_sim_to_selected = 0.0
            for sel_idx in selected:
                sel_emb = np.array(candidates[sel_idx]["embedding"])
                sim = cosine_sim(c_emb, sel_emb)
                max_sim_to_selected = max(max_sim_to_selected, sim)

            mmr_score = lambda_param * relevance - (1.0 - lambda_param) * max_sim_to_selected

            if mmr_score > best_score:
                best_score = mmr_score
                best_idx = idx

        if best_idx is not None:
            selected.append(best_idx)
            remaining.remove(best_idx)
        else:
            break

    # Trả về kết quả kèm theo MMR score làm score mới
    results = []
    for idx in selected:
        results.append(candidates[idx])
    return results


def rerank_rrf(
    ranked_lists: list[list[dict]], top_k: int = 5, k: int = 60
) -> list[dict]:
    """
    Reciprocal Rank Fusion — gộp kết quả từ nhiều ranker.

    RRF(d) = Σ 1 / (k + rank_r(d))
    """
    rrf_scores = {}
    content_map = {}

    for ranked_list in ranked_lists:
        for rank, item in enumerate(ranked_list, 1):
            key = item["content"]
            rrf_scores[key] = rrf_scores.get(key, 0.0) + 1.0 / (k + rank)
            # Giữ lại item và cập nhật metadata/embedding
            if key not in content_map:
                content_map[key] = item.copy()

    sorted_items = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)

    results = []
    for content, score in sorted_items[:top_k]:
        item = content_map[content]
        item["score"] = float(score)
        results.append(item)

    return results


def rerank(
    query: str,
    candidates: list[dict],
    top_k: int = 5,
    method: str = "cross_encoder",
) -> list[dict]:
    """
    Unified reranking interface.
    """
    if method == "cross_encoder":
        return rerank_cross_encoder(query, candidates, top_k)
    elif method == "mmr":
        # Lấy embedding của query
        model = get_embedding_model()
        if model:
            q_emb = model.encode(query).tolist()
        else:
            q_emb = [0.0] * 1024
        return rerank_mmr(q_emb, candidates, top_k)
    elif method == "rrf":
        # RRF cần truyền ranked_lists, ở đây giả lập xem candidates như một danh sách đã xếp hạng
        return rerank_rrf([candidates], top_k)
    else:
        raise ValueError(f"Unknown rerank method: {method}")


if __name__ == "__main__":
    dummy_candidates = [
        {"content": "Điều 248: Tội tàng trữ trái phép chất ma tuý", "score": 0.8, "metadata": {}},
        {"content": "Nghệ sĩ X bị bắt vì sử dụng ma tuý", "score": 0.7, "metadata": {}},
        {"content": "Hình phạt tù từ 2-7 năm cho tội tàng trữ", "score": 0.6, "metadata": {}},
    ]
    results = rerank("hình phạt tàng trữ ma tuý", dummy_candidates, top_k=2)
    for r in results:
        print(f"[{r['score']:.3f}] {r['content']}")
