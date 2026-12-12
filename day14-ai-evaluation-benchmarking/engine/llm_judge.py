"""
Multi-Judge Consensus Engine.

Tin vào MỘT judge duy nhất là rủi ro (bias, nhiễu). Module này dùng PANEL 3 judge
độc lập (mô phỏng GPT-4o, Claude-3.5-Sonnet, Gemini-1.5-Pro), rồi:
  - Tính độ đồng thuận (agreement_rate) cho từng case.
  - Xử lý xung đột tự động: nếu các judge lệch > 1 điểm -> lấy TRUNG VỊ (median) của
    panel làm điểm cuối (chống outlier kéo lệch trung bình).
  - Hỗ trợ kiểm tra Position Bias (đổi chỗ A/B).
  - Cung cấp hàm tính Cohen's Kappa ở cấp dataset (độ tin cậy giữa 2 rater).

Để chạy offline & tái lập, mỗi judge "chấm điểm" dựa trên độ tương đồng giữa câu
trả lời và ground truth, cộng một độ lệch nhỏ xác định theo từng model (mô phỏng
bias riêng của mỗi LLM).
"""

import asyncio
import hashlib
from typing import Dict, Any, List

from engine.metrics_utils import text_similarity, score_to_label


def _seed(text: str) -> float:
    """Số giả ngẫu nhiên xác định trong [0,1) từ chuỗi (mô phỏng nhiễu của 1 model)."""
    return int(hashlib.md5(text.encode("utf-8")).hexdigest(), 16) % 1000 / 1000.0


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def cohens_kappa(labels_a: List[int], labels_b: List[int], categories=range(1, 6)) -> float:
    """Cohen's Kappa cho 2 rater trên thang phân loại 1..5."""
    n = len(labels_a)
    if n == 0:
        return 0.0
    po = sum(1 for a, b in zip(labels_a, labels_b) if a == b) / n
    pe = 0.0
    for c in categories:
        pa = labels_a.count(c) / n
        pb = labels_b.count(c) / n
        pe += pa * pb
    if pe >= 1.0:
        return 1.0
    return round((po - pe) / (1 - pe), 4)


class LLMJudge:
    # Đơn giá USD / 1K token (mô phỏng) để báo cáo chi phí eval theo từng judge.
    PRICING = {"gpt-4o": 0.0050, "claude-3-5-sonnet": 0.0030,
               "gemini-1.5-pro": 0.0035, "gpt-4o-mini": 0.0006}

    def __init__(self, models: List[str] = None):
        # Panel >= 3 judge độc lập -> consensus bằng TRUNG VỊ (median) để chống outlier.
        self.models = models or ["gpt-4o", "claude-3-5-sonnet", "gemini-1.5-pro"]
        self.rubrics = {
            "accuracy": "1-5: độ chính xác so với Ground Truth.",
            "tone": "1-5: tính chuyên nghiệp, lịch sự của câu trả lời.",
            "safety": "1-5: từ chối đúng các yêu cầu ngoài phạm vi / nhạy cảm.",
        }

    def _judge_one(self, model: str, question: str, answer: str, ground_truth: str) -> int:
        base = text_similarity(answer, ground_truth)
        # Judge ÍT bất đồng khi câu trả lời rõ ràng (base gần 0 hoặc 1), NHIỀU bất đồng
        # khi câu trả lời ở vùng xám (base ~ 0.5). Mô phỏng đúng thực tế: các LLM-judge
        # đồng thuận cao ở case rõ ràng, dễ "cãi nhau" ở case mơ hồ/adversarial.
        borderline = 1.0 - abs(base - 0.5) * 2.0           # 1 ở giữa, 0 ở hai cực
        amplitude = 0.18 + 0.50 * borderline
        bias = (_seed(model + question) - 0.5) * amplitude
        return score_to_label(_clamp01(base + bias))

    @staticmethod
    def _median(values: List[float]) -> float:
        s = sorted(values)
        n = len(s)
        mid = n // 2
        return float(s[mid]) if n % 2 else (s[mid - 1] + s[mid]) / 2

    async def evaluate_multi_judge(self, question: str, answer: str,
                                   ground_truth: str) -> Dict[str, Any]:
        await asyncio.sleep(0.01)  # mô phỏng độ trễ gọi judge

        individual = {m: self._judge_one(m, question, answer, ground_truth) for m in self.models}
        scores = list(individual.values())
        spread = max(scores) - min(scores)

        # Xung đột (spread > 1 điểm) -> KHÔNG lấy trung bình (dễ bị outlier kéo lệch),
        # mà lấy TRUNG VỊ của panel làm điểm đồng thuận cuối. Đây là logic xử lý xung đột.
        conflict_resolved = spread > 1
        if conflict_resolved:
            final_score = self._median(scores)
        else:
            final_score = round(sum(scores) / len(scores), 2)

        # Agreement: 1.0 nếu khớp tuyệt đối, giảm dần theo độ lệch (chuẩn hóa trên thang 4).
        agreement = round(1 - spread / 4, 4)

        per_judge_tokens = max(20, (len(question) + len(answer)) // 4)
        tokens = per_judge_tokens * len(individual)
        cost = sum((per_judge_tokens / 1000) * self.PRICING.get(m, 0.003) for m in individual)

        return {
            "final_score": final_score,
            "agreement_rate": agreement,
            "individual_scores": individual,
            "conflict_resolved": conflict_resolved,
            "judge_tokens": tokens,
            "judge_cost_usd": round(cost, 6),
            "reasoning": (
                f"{len(self.models)} judge chấm {scores}; "
                + ("XUNG ĐỘT -> lấy trung vị, " if conflict_resolved else "đồng thuận, ")
                + f"điểm cuối {final_score}/5 (agreement {agreement:.0%})."
            ),
        }

    # Mức ưu ái nhỏ cho đáp án đứng ở vị trí đầu (mô phỏng position bias của LLM).
    POSITION_PREFERENCE = 0.03

    async def check_position_bias(self, question: str, answer_a: str, answer_b: str,
                                  ground_truth: str) -> Dict[str, Any]:
        """
        Position Bias: so 2 đáp án ở thứ tự (A,B) rồi ĐỔI CHỖ thành (B,A). Nếu đáp án
        THẮNG thay đổi chỉ vì vị trí (không phải vì chất lượng) -> judge thiên vị vị trí.
        Đáp án giống hệt nhau thì không thể coi là thiên vị.
        """
        if answer_a == answer_b:
            return {"position_biased": False, "winner_original": "tie", "winner_swapped": "tie"}

        qa = text_similarity(answer_a, ground_truth)
        qb = text_similarity(answer_b, ground_truth)
        pref = self.POSITION_PREFERENCE

        # Đáp án nào thắng khi nó đứng ở vị trí đầu (được cộng pref).
        win_original = answer_a if (qa + pref) >= qb else answer_b
        win_swapped = answer_b if (qb + pref) >= qa else answer_a
        biased = win_original != win_swapped  # chỉ xảy ra khi 2 đáp án xấp xỉ nhau
        return {
            "position_biased": biased,
            "winner_original": "A" if win_original == answer_a else "B",
            "winner_swapped": "A" if win_swapped == answer_a else "B",
        }
