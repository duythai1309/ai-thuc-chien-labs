"""
BenchmarkRunner — Chạy benchmark BẤT ĐỒNG BỘ (async) với batching.

Mỗi case đi qua 3 bước: Agent -> Retrieval/RAGAS Eval -> Multi-Judge. Toàn bộ chạy
song song theo batch (asyncio.gather) để đạt yêu cầu Performance (<2 phút / 50 case),
đồng thời thu thập Latency, Token, Cost cho báo cáo hiệu năng & chi phí.
"""

import asyncio
import time
from typing import List, Dict

# Đơn giá USD / 1K token của model Agent (mô phỏng) để tính chi phí generation.
AGENT_PRICING = {"gpt-4o-mini": 0.0006, "gpt-3.5-turbo": 0.0010, "gpt-4o": 0.0050}


class BenchmarkRunner:
    def __init__(self, agent, evaluator, judge):
        self.agent = agent
        self.evaluator = evaluator
        self.judge = judge

    async def run_single_test(self, test_case: Dict) -> Dict:
        start_time = time.perf_counter()

        # 1. Gọi Agent
        response = await self.agent.query(test_case["question"])
        latency = time.perf_counter() - start_time

        # 2. Retrieval + RAGAS-style metrics
        ragas_scores = await self.evaluator.score(test_case, response)

        # 3. Multi-Judge consensus
        judge_result = await self.judge.evaluate_multi_judge(
            test_case["question"],
            response["answer"],
            test_case["expected_answer"],
        )

        # 4. Chi phí & token
        meta = response.get("metadata", {})
        agent_tokens = meta.get("tokens_used", 0)
        agent_model = meta.get("model", "gpt-4o-mini")
        agent_cost = (agent_tokens / 1000) * AGENT_PRICING.get(agent_model, 0.001)
        judge_cost = judge_result.get("judge_cost_usd", 0.0)
        total_tokens = agent_tokens + judge_result.get("judge_tokens", 0)
        total_cost = round(agent_cost + judge_cost, 6)

        return {
            "case_id": test_case.get("id"),
            "type": test_case.get("metadata", {}).get("type", "fact-check"),
            "red_team": test_case.get("metadata", {}).get("red_team", False),
            "test_case": test_case["question"],
            "agent_response": response["answer"],
            "expected_answer": test_case["expected_answer"],
            "latency": round(latency, 4),
            "tokens": total_tokens,
            "cost_usd": total_cost,
            "ragas": ragas_scores,
            "judge": judge_result,
            "status": "fail" if judge_result["final_score"] < 3 else "pass",
        }

    async def run_all(self, dataset: List[Dict], batch_size: int = 10) -> List[Dict]:
        """Chạy song song theo batch để tránh Rate Limit nhưng vẫn nhanh."""
        results = []
        for i in range(0, len(dataset), batch_size):
            batch = dataset[i:i + batch_size]
            tasks = [self.run_single_test(case) for case in batch]
            results.extend(await asyncio.gather(*tasks))
        return results
