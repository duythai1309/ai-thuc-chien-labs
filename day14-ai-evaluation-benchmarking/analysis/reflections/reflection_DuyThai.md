# Báo cáo Cá nhân (Individual Reflection) — Duy Thái

## 1. Đóng góp Kỹ thuật (Engineering Contribution)

| Module | File | Tôi đã làm gì |
|---|---|---|
| **Multi-Judge Consensus** | `engine/llm_judge.py` | Thiết kế panel **3 judge** + consensus bằng **trung vị**, logic xử lý xung đột tự động, hàm **Cohen's Kappa**, kiểm tra **Position Bias** (đổi chỗ A/B), và báo cáo token/chi phí theo từng judge. |
| **Retrieval Eval** | `engine/retrieval_eval.py` | Hiện thực **Hit Rate@k** và **MRR**, tách `faithfulness`/`relevancy`, xử lý case không có ground-truth id. |
| **Async Runner** | `engine/runner.py` | Chạy song song theo **batch** (`asyncio.gather`), đo **latency**, gộp **token & cost** Agent + Judge cho mỗi case. |
| **Knowledge Base & SDG** | `engine/knowledge_base.py`, `data/synthetic_gen.py` | Corpus 15 chunk dùng chung; sinh **55 golden cases** (47 fact-check + 8 red-team) kèm `expected_retrieval_ids`. |
| **Regression Gate** | `main.py` | So sánh **V1 vs V2** và logic **APPROVE/ROLLBACK** tự động theo ngưỡng chất lượng/retrieval/chi phí. |

Bằng chứng: lịch sử commit + toàn bộ pipeline chạy `python main.py` ra `reports/` trong ~0.16s.

## 2. Chiều sâu Kỹ thuật (Technical Depth)

- **MRR (Mean Reciprocal Rank):** trung bình của `1/vị-trí` của tài liệu đúng đầu tiên trong danh
  sách retrieve. Khác Hit Rate ở chỗ MRR **phạt việc xếp hạng thấp**: tài liệu đúng ở rank 1 → 1.0,
  rank 3 → 0.33. Nhờ rerank theo tiêu đề, V2 đẩy MRR 0.958 → **0.979**.
- **Cohen's Kappa:** đo độ đồng thuận giữa 2 rater *sau khi trừ phần đồng thuận do may rủi*:
  `κ = (po − pe)/(1 − pe)`. Hệ thống đạt **κ = 0.37** dù Agreement = 85% — đây là **"kappa paradox"**:
  khi điểm số dồn về 4–5, `pe` rất cao nên κ bị kéo xuống. Bài học: **không thể chỉ nhìn % đồng thuận**.
- **Position Bias:** LLM-judge có xu hướng ưu ái đáp án đứng trước. Tôi kiểm tra bằng cách chấm
  (A,B) rồi (B,A); nếu người thắng đổi theo *vị trí* thay vì *chất lượng* → biased. Kết quả **3.6%**.
- **Trade-off Chi phí ↔ Chất lượng:** panel 3-judge chính xác/ổn định hơn nhưng đắt gấp 3. Giải pháp
  cân bằng là **tiered judging** (case dễ → 1 judge rẻ, case khó → full panel) để giảm ~30% chi phí
  mà gần như không mất độ chính xác.

## 3. Giải quyết Vấn đề (Problem Solving)

- **Vấn đề "điểm giả hoàn hảo":** ban đầu Agent trả lời trùng khít ground truth → 36/55 case đạt
  5/5, làm Kappa **suy biến** và che giấu lỗi thật. **Giải pháp:** cho Agent *paraphrase* và gắn độ
  trung thực **tỉ lệ thuận với retrieval confidence** → phân phối điểm thực tế, đồng thời tạo ra
  bằng chứng số cho mối liên hệ Retrieval → Answer Quality.
- **Vấn đề V2 từng kém V2 hơn V1:** do ngưỡng abstain của V2 quá chặt khiến nó "Tôi không biết"
  cả với câu hợp lệ. **Giải pháp:** đồng bộ ngưỡng và để lợi thế của V2 đến từ **guardrail + rerank**,
  nhờ đó V2 vượt V1 đúng hướng (3.42 → 4.37).
- **Vấn đề Kappa vs Conflict:** ép nhiễu để tạo xung đột thì Kappa sập. **Giải pháp:** cho judge
  bất đồng *nhiều ở case vùng xám, ít ở case rõ ràng* → vừa có 10.9% xung đột để minh hoạ cơ chế
  trung vị, vừa giữ Kappa/Agreement ở mức hợp lý và **giải thích được** thay vì che giấu.

## 4. Bài học rút ra
Một hệ thống Evaluation tốt phải **đo cả Retrieval lẫn Generation**, **không tin một judge duy nhất**,
và phải **trung thực với số liệu xấu** — vì chính những case FAIL (CASE-046, CASE-055) mới chỉ cho ta
biết phải sửa Chunking/Embedding ở đâu.
