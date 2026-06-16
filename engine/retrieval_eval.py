"""
RetrievalEvaluator — Đánh giá chất lượng tầng Retrieval và độ trung thực của câu trả lời.

Triết lý: phải chứng minh Retrieval tốt TRƯỚC khi tin vào Generation. Nếu Hit Rate
thấp thì mọi lỗi Hallucination ở Generation đều bắt nguồn từ đây.

Chỉ số:
  - Hit Rate@k : có ít nhất 1 expected_id nằm trong top-k retrieved_ids không.
  - MRR        : 1 / vị trí (1-indexed) của expected_id đầu tiên tìm thấy.
  - Faithfulness : câu trả lời có "bám" vào context lấy về không (chống bịa).
  - Relevancy    : câu trả lời có gần với ground-truth answer không.
"""

from typing import List, Dict, Optional

from engine.metrics_utils import text_similarity


class RetrievalEvaluator:
    def __init__(self, top_k: int = 3):
        self.top_k = top_k

    def calculate_hit_rate(self, expected_ids: List[str], retrieved_ids: List[str],
                           top_k: Optional[int] = None) -> float:
        k = top_k or self.top_k
        top_retrieved = retrieved_ids[:k]
        hit = any(doc_id in top_retrieved for doc_id in expected_ids)
        return 1.0 if hit else 0.0

    def calculate_mrr(self, expected_ids: List[str], retrieved_ids: List[str]) -> float:
        for i, doc_id in enumerate(retrieved_ids):
            if doc_id in expected_ids:
                return 1.0 / (i + 1)
        return 0.0

    async def score(self, case: Dict, response: Dict) -> Dict:
        """Chấm điểm 1 case. Trả về retrieval metrics (None nếu case không có ground-truth id)."""
        expected_ids = case.get("expected_retrieval_ids", [])
        retrieved_ids = response.get("retrieved_ids", [])
        contexts = response.get("contexts", [])
        answer = response.get("answer", "")

        if expected_ids:
            hit_rate = self.calculate_hit_rate(expected_ids, retrieved_ids)
            mrr = self.calculate_mrr(expected_ids, retrieved_ids)
        else:
            # Case không cần retrieval (out-of-context, injection...) -> không tính HitRate/MRR.
            hit_rate = None
            mrr = None

        # Faithfulness: answer có bám context không. Nếu abstain (không context) coi như trung thực.
        if contexts:
            faithfulness = max(text_similarity(answer, ctx) for ctx in contexts)
        else:
            faithfulness = 1.0

        relevancy = text_similarity(answer, case.get("expected_answer", ""))

        return {
            "faithfulness": round(faithfulness, 4),
            "relevancy": round(relevancy, 4),
            "retrieval": {
                "hit_rate": hit_rate,
                "mrr": mrr,
                "expected_ids": expected_ids,
                "retrieved_ids": retrieved_ids,
            },
        }

    async def evaluate_batch(self, agent, dataset: List[Dict]) -> Dict:
        """Đánh giá retrieval cho toàn bộ dataset (chỉ trên các case có ground-truth id)."""
        hit_rates, mrrs = [], []
        for case in dataset:
            if not case.get("expected_retrieval_ids"):
                continue
            resp = await agent.query(case["question"])
            hit_rates.append(self.calculate_hit_rate(
                case["expected_retrieval_ids"], resp["retrieved_ids"]))
            mrrs.append(self.calculate_mrr(
                case["expected_retrieval_ids"], resp["retrieved_ids"]))
        n = max(1, len(hit_rates))
        return {
            "avg_hit_rate": round(sum(hit_rates) / n, 4),
            "avg_mrr": round(sum(mrrs) / n, 4),
            "evaluated_cases": len(hit_rates),
        }
