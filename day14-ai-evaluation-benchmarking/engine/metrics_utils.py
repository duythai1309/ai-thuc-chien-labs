"""Tiện ích đo lường dùng chung cho Evaluator và Judge (deterministic, không cần API)."""

import re
from difflib import SequenceMatcher
from typing import List


def _tokens(text: str) -> List[str]:
    return re.findall(r"\w+", text.lower(), flags=re.UNICODE)


def text_similarity(a: str, b: str) -> float:
    """
    Độ tương đồng [0,1] giữa 2 chuỗi, kết hợp:
      - Jaccard trên tập token (bắt được trùng nội dung dù khác thứ tự)
      - SequenceMatcher ratio (bắt được cấu trúc/chuỗi con)
    Dùng làm tín hiệu "đúng/sai" thay cho LLM trong môi trường offline.
    """
    if not a or not b:
        return 0.0
    ta, tb = set(_tokens(a)), set(_tokens(b))
    jaccard = len(ta & tb) / len(ta | tb) if (ta | tb) else 0.0
    ratio = SequenceMatcher(None, a.lower(), b.lower()).ratio()
    return round(0.6 * jaccard + 0.4 * ratio, 4)


def score_to_label(score: float) -> int:
    """Quy đổi điểm tương đồng [0,1] -> thang Likert 1..5 (dùng cho Judge)."""
    return max(1, min(5, 1 + round(score * 4)))
