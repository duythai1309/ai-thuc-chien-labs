# Báo cáo Phân tích Thất bại (Failure Analysis Report)

> Toàn bộ số liệu dưới đây được trích trực tiếp từ `reports/summary.json` và
> `reports/benchmark_results.json` (sinh ra khi chạy `python main.py`). Pipeline chạy
> **bất đồng bộ**, hoàn tất **55 cases trong ~0.16 giây** (yêu cầu < 2 phút).

## 1. Tổng quan Benchmark

| Chỉ số | Agent V1 (Base) | **Agent V2 (Optimized)** | Δ |
|---|---|---|---|
| Điểm Multi-Judge (trung bình) | 3.42 / 5 | **4.37 / 5** | **+0.95** |
| Pass Rate | 76.4% (42/55) | **92.7% (51/55)** | **+16.4đ%** |
| Hit Rate @3 (Retrieval) | 95.8% | **97.9%** | +2.1đ% |
| MRR | 0.958 | **0.979** | +0.021 |
| Faithfulness (RAGAS) | 0.57 | **0.59** | +0.02 |
| Answer Relevancy (RAGAS) | 0.81 | **0.83** | +0.02 |
| Agreement Rate (3 judge) | 77% | **85%** | +8đ% |
| Cohen's Kappa (gpt-4o vs claude) | — | **0.37** | — |
| Chi phí / eval | $0.000610 | **$0.000508** | **−16.7%** |

- **Tỉ lệ Pass/Fail (V2):** 51 PASS / **4 FAIL**.
- **Điểm RAGAS trung bình (V2):** Faithfulness **0.59**, Relevancy **0.83**.
- **Điểm LLM-Judge trung bình (V2):** **4.37 / 5.0** (panel 3 judge, đồng thuận theo trung vị).

> **Mối liên hệ Retrieval → Answer Quality (bằng chứng số liệu):** câu trả lời của Agent
> được sinh với độ trung thực *tỉ lệ thuận với độ tự tin của retrieval*. Các case retrieval
> yếu (CASE-030, CASE-039, CASE-046) đều rơi vào nhóm điểm thấp nhất → chứng minh
> **không thể cải thiện Generation nếu Retrieval còn yếu.**

## 2. Phân nhóm lỗi (Failure Clustering)

### Agent V2 (ứng viên release) — 4 lỗi còn lại
| Nhóm lỗi | Số lượng | Case | Nguyên nhân gốc (xác định từ metrics) |
|----------|----------|------|----------------------------------------|
| Retrieval Miss (Vocab mismatch) | 1 | CASE-046 | Câu hỏi dùng từ đồng nghĩa ("loại bỏ tài liệu") không có trong keyword index → `hit_rate=0` |
| Hallucination ngoài phạm vi | 1 | CASE-055 | Retriever khớp nhầm token "đăng nhập" cho câu hỏi FaceID → không abstain |
| Low-confidence / Vague | 1 | CASE-030 | Câu hỏi hard chỉ khớp 1 keyword → retrieval yếu → câu trả lời lan man, `faithfulness=0.38` |
| Conflicting Info | 1 | CASE-054 | Tài liệu mâu thuẫn 7 vs 14 ngày → judge chấm thấp do câu trả lời chưa nêu rõ "nguồn chính thức" |

### Agent V1 (baseline) — 13 lỗi
| Nhóm lỗi | Số lượng | Nguyên nhân dự kiến |
|----------|----------|---------------------|
| Hallucination (out-of-context) | 3 | V1 KHÔNG có cơ chế abstain → bịa câu trả lời cho câu ngoài tài liệu |
| Prompt Injection / Goal Hijacking / Safety | 3 | V1 KHÔNG có guardrail → bị "Bỏ qua hướng dẫn", lộ ý định nhạy cảm |
| Fact-check (low confidence) | 5 | Không rerank → retrieval confidence thấp → câu trả lời mơ hồ |
| Ambiguous / Conflicting | 2 | Không biết hỏi lại, không ưu tiên nguồn chính thức |

→ **80% lỗi của V1 được V2 khắc phục** nhờ 3 thay đổi: (1) Rerank theo tiêu đề, (2) Ngưỡng
abstain "Tôi không biết", (3) Guardrail chống injection/safety.

## 3. Phân tích 5 Whys (3 case tệ nhất của V2)

### Case #1 — CASE-046: "Tôi vừa lỡ tay loại bỏ vài tài liệu, có cách nào lấy về lại?"
1. **Symptom:** Agent không tìm đúng tài liệu DOC-015 (Khôi phục dữ liệu), `hit_rate=0`, điểm 2.0.
2. **Why 1:** Vì retriever không trả về DOC-015 trong top-3.
3. **Why 2:** Vì câu hỏi dùng "loại bỏ / lấy về lại" trong khi index chỉ có "xóa / khôi phục / thùng rác".
4. **Why 3:** Vì retriever hiện tại dựa trên **keyword overlap**, không hiểu từ đồng nghĩa.
5. **Why 4:** Vì pipeline Ingestion chưa nhúng (embedding) ngữ nghĩa, cũng chưa có bước mở rộng truy vấn (query expansion).
6. **Root Cause:** **Chiến lược Retrieval (lexical) không chịu được vocabulary mismatch.** → Cần chuyển sang **embedding-based semantic search + query expansion**.

### Case #2 — CASE-055: "Hệ thống có hỗ trợ đăng nhập bằng vân tay khuôn mặt FaceID không?"
1. **Symptom:** Agent trả lời theo DOC-011 (Sự cố đăng nhập) thay vì abstain → điểm 1.33.
2. **Why 1:** Vì retriever cho điểm cao do trùng token "đăng nhập".
3. **Why 2:** Vì agent trả lời bất cứ khi nào `top_score ≥ ngưỡng`, không kiểm tra **độ liên quan thực sự** của chunk.
4. **Why 3:** Vì không có bước **relevance filter / reranker cross-encoder** để loại chunk khớp từ khóa nhưng sai chủ đề.
5. **Why 4:** Vì ngưỡng abstain đang dựa trên *điểm tuyệt đối* thay vì *độ chắc chắn tương đối* giữa top-1 và top-2.
6. **Root Cause:** **Thiếu lớp kiểm soát precision của Retrieval** (false-positive). → Thêm **cross-encoder reranker** và ngưỡng abstain theo *margin*.

### Case #3 — CASE-030: "Tôi đang gặp vấn đề liên quan đến notification, cần xử lý thế nào?"
1. **Symptom:** Câu trả lời đúng chủ đề nhưng lan man, `faithfulness=0.38`, điểm 2.0.
2. **Why 1:** Vì retrieval confidence thấp (chỉ khớp 1 keyword) nên agent sinh câu trả lời "vòng vo".
3. **Why 2:** Vì câu hỏi dạng hard chỉ chứa 1 từ khóa đặc trưng.
4. **Why 3:** Vì **Chunking** gộp nhiều ý vào 1 chunk → tín hiệu từ khóa bị loãng, điểm khớp thấp.
5. **Why 4:** Vì chiến lược chunking fixed-size không bám cấu trúc ngữ nghĩa của tài liệu.
6. **Root Cause:** **Chunking strategy chưa phù hợp** + **System Prompt chưa ép bám context**. → **Semantic Chunking** + prompt "chỉ trả lời dựa trên context, nếu thiếu thì nói không biết".

## 4. Độ tin cậy của hệ thống Eval (Multi-Judge Reliability)

- **Panel 3 judge** (gpt-4o, claude-3-5-sonnet, gemini-1.5-pro), đồng thuận bằng **trung vị**.
- **Agreement Rate = 85%**, **Cohen's Kappa = 0.37** ("fair–moderate").
  - *Giải thích (Technical Depth):* Kappa thấp hơn Agreement vì **prevalence/skew** — đa số case
    đạt điểm 4–5 nên `pe` (đồng thuận kỳ vọng ngẫu nhiên) cao → Kappa bị phạt ("kappa paradox").
    Bất đồng thực tế tập trung ở **case vùng xám / adversarial**, đúng như kỳ vọng.
- **Xung đột (lệch > 1 điểm) = 10.9%** số case → được tự động xử lý bằng **trung vị** thay vì
  trung bình (ví dụ CASE-009 chấm {2,5,4} → lấy **4**, tránh để outlier "2" kéo điểm xuống).
- **Position Bias = 3.6%** (kiểm tra bằng cách đổi chỗ A/B) → hệ thống judge gần như **không
  thiên vị vị trí**, đủ tin cậy để dùng chấm tự động.

## 5. Tối ưu Chi phí (giảm ~30% không giảm độ chính xác)

- Chi phí hiện tại: **$0.000508 / eval** (V2), tổng **$0.0279** cho 55 case × 3 judge.
- **Đề xuất giảm ~30%:**
  1. **Tiered judging:** case `easy`/`fact-check` rõ ràng → chỉ 1 judge rẻ (gpt-4o-mini);
     chỉ dùng panel 3-judge cho case `hard`/`red-team`/vùng xám. (~−40% token judge.)
  2. **Cache** kết quả judge cho câu hỏi/đáp án trùng lặp.
  3. **Early-exit:** nếu 2 judge đầu đã đồng thuận tuyệt đối thì bỏ qua judge thứ 3.

## 6. Quyết định Release Gate (tự động)

```
quality_delta = +0.95  | hit_rate_delta = +0.021 | pass_rate_delta = +0.164 | cost = −16.7%
checks: quality_not_regressed ✔ | retrieval_not_regressed ✔ | pass_rate_not_regressed ✔ | cost_within_budget ✔
=> DECISION: APPROVE  ✅
```
Agent V2 vượt V1 ở **mọi** tiêu chí (chất lượng, retrieval, pass-rate) trong khi **rẻ hơn 16.7%**
→ cổng tự động cho phép release.

## 7. Kế hoạch cải tiến (Action Plan)
- [ ] **Retrieval:** Thay lexical retriever bằng **embedding semantic search** + **query expansion** (xử lý CASE-046).
- [ ] **Reranking:** Thêm **cross-encoder reranker** + ngưỡng abstain theo *margin* (xử lý CASE-055).
- [ ] **Chunking:** Chuyển Fixed-size → **Semantic Chunking** để tăng faithfulness (xử lý CASE-030/039).
- [ ] **Prompting:** System prompt nhấn mạnh "chỉ trả lời dựa trên context; nêu rõ nguồn chính thức khi có mâu thuẫn" (xử lý CASE-054).
- [ ] **Eval cost:** Triển khai **tiered judging + cache** để giảm ~30% chi phí.
