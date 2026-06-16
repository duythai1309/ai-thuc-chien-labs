"""
Entry point của AI Evaluation Factory.

Quy trình:
  1. Load Golden Dataset (data/golden_set.jsonl).
  2. Benchmark song song Agent V1 (base) và V2 (optimized).
  3. Tổng hợp đầy đủ metrics: Quality (Judge), Retrieval (Hit Rate/MRR),
     Reliability (Agreement, Cohen's Kappa), Performance (Latency), Cost (Token/$).
  4. Regression Gate: tự động quyết định APPROVE / ROLLBACK khi so V2 với V1.
  5. Xuất reports/summary.json và reports/benchmark_results.json.

Chạy hoàn toàn offline (deterministic) — không cần API key.
"""

import asyncio
import json
import os
import time
from typing import Dict, List

from engine.runner import BenchmarkRunner
from engine.retrieval_eval import RetrievalEvaluator
from engine.llm_judge import LLMJudge, cohens_kappa
from agent.main_agent import MainAgent

GOLDEN_PATH = "data/golden_set.jsonl"
# Panel 3 judge độc lập (vượt yêu cầu tối thiểu 2 judge) -> consensus bằng trung vị.
PRIMARY_JUDGES = ["gpt-4o", "claude-3-5-sonnet", "gemini-1.5-pro"]


def load_dataset() -> List[Dict]:
    with open(GOLDEN_PATH, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _mean(values: List[float]) -> float:
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else 0.0


def summarize(results: List[Dict], runtime: float) -> Dict:
    """Tổng hợp toàn bộ chỉ số từ kết quả per-case."""
    total = len(results)
    hit_rates = [r["ragas"]["retrieval"]["hit_rate"] for r in results]
    mrrs = [r["ragas"]["retrieval"]["mrr"] for r in results]

    labels_a = [r["judge"]["individual_scores"].get(PRIMARY_JUDGES[0]) for r in results]
    labels_b = [r["judge"]["individual_scores"].get(PRIMARY_JUDGES[1]) for r in results]
    kappa = cohens_kappa([x for x in labels_a if x is not None],
                         [x for x in labels_b if x is not None])

    total_cost = round(sum(r["cost_usd"] for r in results), 6)
    total_tokens = sum(r["tokens"] for r in results)

    return {
        "avg_score": round(_mean([r["judge"]["final_score"] for r in results]), 4),
        "pass_rate": round(_mean([1.0 if r["status"] == "pass" else 0.0 for r in results]), 4),
        "hit_rate": round(_mean(hit_rates), 4),
        "mrr": round(_mean(mrrs), 4),
        "faithfulness": round(_mean([r["ragas"]["faithfulness"] for r in results]), 4),
        "relevancy": round(_mean([r["ragas"]["relevancy"] for r in results]), 4),
        "agreement_rate": round(_mean([r["judge"]["agreement_rate"] for r in results]), 4),
        "cohens_kappa": kappa,
        "conflict_rate": round(_mean([1.0 if r["judge"]["conflict_resolved"] else 0.0
                                      for r in results]), 4),
        "avg_latency": round(_mean([r["latency"] for r in results]), 4),
        "total_tokens": total_tokens,
        "total_cost_usd": total_cost,
        "cost_per_eval_usd": round(total_cost / total, 6) if total else 0.0,
        "total_runtime_sec": round(runtime, 2),
    }


async def run_benchmark(version: str, dataset: List[Dict]) -> Dict:
    print(f"🚀 Benchmark {version} trên {len(dataset)} cases...")
    agent = MainAgent(version=version)
    runner = BenchmarkRunner(agent, RetrievalEvaluator(), LLMJudge(models=PRIMARY_JUDGES))

    start = time.perf_counter()
    results = await runner.run_all(dataset)
    runtime = time.perf_counter() - start

    metrics = summarize(results, runtime)
    print(f"   ✔ {version}: score={metrics['avg_score']}/5 | hit_rate={metrics['hit_rate']:.0%} "
          f"| agreement={metrics['agreement_rate']:.0%} | {runtime:.1f}s")
    return {"results": results, "metrics": metrics}


async def position_bias_audit(judge: LLMJudge, v1_results, v2_results, dataset) -> Dict:
    """Kiểm tra Position Bias bằng cách so từng cặp (đáp án V1 vs V2) và đổi chỗ."""
    biased = 0
    n = 0
    for case, r1, r2 in zip(dataset, v1_results, v2_results):
        audit = await judge.check_position_bias(
            case["question"], r1["agent_response"], r2["agent_response"], case["expected_answer"])
        biased += 1 if audit["position_biased"] else 0
        n += 1
    return {"position_bias_rate": round(biased / n, 4) if n else 0.0, "pairs_audited": n}


def decide_release_gate(v1: Dict, v2: Dict) -> Dict:
    """Auto Release Gate: APPROVE chỉ khi V2 không thụt lùi về chất lượng/retrieval và chi phí ổn."""
    quality_delta = round(v2["avg_score"] - v1["avg_score"], 4)
    hit_delta = round(v2["hit_rate"] - v1["hit_rate"], 4)
    pass_delta = round(v2["pass_rate"] - v1["pass_rate"], 4)
    cost_increase = ((v2["cost_per_eval_usd"] - v1["cost_per_eval_usd"])
                     / v1["cost_per_eval_usd"]) if v1["cost_per_eval_usd"] else 0.0

    checks = {
        "quality_not_regressed": quality_delta >= 0,
        "retrieval_not_regressed": hit_delta >= 0,
        "pass_rate_not_regressed": pass_delta >= 0,
        "cost_within_budget": cost_increase <= 0.20,  # cho phép tăng tối đa 20%
    }
    approved = all(checks.values())
    return {
        "decision": "APPROVE" if approved else "ROLLBACK",
        "quality_delta": quality_delta,
        "hit_rate_delta": hit_delta,
        "pass_rate_delta": pass_delta,
        "cost_increase_pct": round(cost_increase * 100, 2),
        "checks": checks,
    }


async def main():
    if not os.path.exists(GOLDEN_PATH):
        print("❌ Thiếu data/golden_set.jsonl. Hãy chạy 'python data/synthetic_gen.py' trước.")
        return
    dataset = load_dataset()
    if not dataset:
        print("❌ Golden dataset rỗng.")
        return

    v1 = await run_benchmark("v1", dataset)
    v2 = await run_benchmark("v2", dataset)

    bias = await position_bias_audit(
        LLMJudge(models=PRIMARY_JUDGES), v1["results"], v2["results"], dataset)
    v2["metrics"]["position_bias_rate"] = bias["position_bias_rate"]

    gate = decide_release_gate(v1["metrics"], v2["metrics"])

    print("\n📊 --- REGRESSION (V1 base vs V2 optimized) ---")
    print(f"   Score:    {v1['metrics']['avg_score']} -> {v2['metrics']['avg_score']} "
          f"(Δ {gate['quality_delta']:+})")
    print(f"   HitRate:  {v1['metrics']['hit_rate']:.0%} -> {v2['metrics']['hit_rate']:.0%} "
          f"(Δ {gate['hit_rate_delta']:+})")
    print(f"   PassRate: {v1['metrics']['pass_rate']:.0%} -> {v2['metrics']['pass_rate']:.0%}")
    print(f"   Cost/eval:${v1['metrics']['cost_per_eval_usd']} -> "
          f"${v2['metrics']['cost_per_eval_usd']} ({gate['cost_increase_pct']:+}%)")

    # summary.json: metrics cấp cao nhất là của V2 (ứng viên release) + section regression.
    summary = {
        "metadata": {
            "version": "Agent_V2_Optimized",
            "baseline_version": "Agent_V1_Base",
            "total": len(dataset),
            "red_team_cases": sum(1 for c in dataset if c["metadata"].get("red_team")),
            "judges": PRIMARY_JUDGES,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
        "metrics": v2["metrics"],
        "regression": {
            "v1_metrics": v1["metrics"],
            "v2_metrics": v2["metrics"],
            "release_gate": gate,
        },
        "cost_report": {
            "v1_total_cost_usd": v1["metrics"]["total_cost_usd"],
            "v2_total_cost_usd": v2["metrics"]["total_cost_usd"],
            "v2_cost_per_eval_usd": v2["metrics"]["cost_per_eval_usd"],
            "note": ("Đề xuất giảm ~30% chi phí: route câu hỏi 'easy' sang single-judge "
                     "rẻ (gpt-4o-mini) và chỉ dùng 2-judge consensus cho case khó/red-team; "
                     "bật cache cho câu trùng lặp."),
        },
    }

    os.makedirs("reports", exist_ok=True)
    with open("reports/summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    with open("reports/benchmark_results.json", "w", encoding="utf-8") as f:
        json.dump(v2["results"], f, ensure_ascii=False, indent=2)
    # Lưu thêm kết quả V1 để phục vụ failure analysis.
    with open("reports/benchmark_results_v1.json", "w", encoding="utf-8") as f:
        json.dump(v1["results"], f, ensure_ascii=False, indent=2)

    print(f"\n🔁 Position bias rate: {bias['position_bias_rate']:.0%} | "
          f"Cohen's Kappa (V2): {v2['metrics']['cohens_kappa']}")
    if gate["decision"] == "APPROVE":
        print("✅ RELEASE GATE: APPROVE — V2 vượt V1, cho phép release.")
    else:
        failed = [k for k, ok in gate["checks"].items() if not ok]
        print(f"❌ RELEASE GATE: ROLLBACK — không đạt: {', '.join(failed)}")
    print("📄 Đã ghi reports/summary.json & reports/benchmark_results.json")


if __name__ == "__main__":
    asyncio.run(main())
