# Quality report — Lab Day 10 (nhóm)

**run_id:** `clean-run`  
**Ngày:** 2026-06-10

---

## 1. Tóm tắt số liệu

| Chỉ số | Trước (Inject bad) | Sau (Clean run) | Ghi chú |
|--------|---------------------|-----------------|---------|
| raw_records | 247 | 247 | |
| cleaned_records | 34 | 34 | |
| quarantine_records | 213 | 213 | |
| Expectation halt? | Yes (E3 failed) | No (All OK) | E3 halts on stale 14-day refund window |

---

## 2. Before / after retrieval (bắt buộc)

> Bằng chứng so sánh chi tiết từ file [eval_after_fix.csv](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/artifacts/eval/eval_after_fix.csv) và [after_inject_bad.csv](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/artifacts/eval/after_inject_bad.csv).

**Câu hỏi then chốt:** refund window (`q_refund_window`)  
- **Trước (Inject bad):**
  - `top1_doc_id`: `policy_refund_v4`
  - `top1_preview`: `Yêu cầu hoàn tiền được chấp nhận trong vòng 14 ngày làm việc kể từ xác nhận đơn.`
  - `contains_expected`: `yes`, `hits_forbidden`: `yes`, `top1_doc_expected`: `yes`
- **Sau (Clean run):**
  - `top1_doc_id`: `policy_refund_v4`
  - `top1_preview`: `Yêu cầu hoàn tiền được chấp nhận trong vòng 7 ngày làm việc kể từ xác nhận đơn. [cleaned: stale_refund_window]`
  - `contains_expected`: `yes`, `hits_forbidden`: `no`, `top1_doc_expected`: `yes`

**Versioning HR:** `q_hr_annual_leave_under3`
- **Trước (Inject bad) & Sau (Clean run):**
  - `top1_doc_id`: `hr_leave_policy`
  - `top1_preview`: `Nhân viên dưới 3 năm kinh nghiệm được 12 ngày phép năm theo chính sách 2026.`
  - `contains_expected`: `yes`, `hits_forbidden`: `no`, `top1_doc_expected`: `yes`
  - *Ghi chú:* Nhờ Rule 7, các bản ghi cũ của năm 2025 có cụm từ "10 ngày phép năm" đã bị cách ly triệt để khỏi cơ sở dữ liệu.

---

## 3. Freshness & monitor

- **Kết quả `freshness_check`:** `FAIL`
- **Giải thích:** Dữ liệu raw CSV có thời điểm xuất cuối cùng (`latest_exported_at`) vào ngày `2026-04-10T00:00:00`. So với thời điểm chạy pipeline hiện tại (tháng 6/2026), dữ liệu đã trễ khoảng hơn 1400 giờ, vượt xa ngưỡng SLA là 24 giờ. Trạng thái FAIL này phản ánh đúng thực tế của một pipeline giám sát khi nguồn dữ liệu bị stale.

---

## 4. Corruption inject (Sprint 3)

- **Mô tả kịch bản tiêm dữ liệu lỗi:** Chạy pipeline với tùy chọn `--no-refund-fix` để giữ nguyên thông tin stale refund window "14 ngày làm việc" và sử dụng `--skip-validate` để tắt chế độ tự động dừng (halt) của bộ kiểm thử chất lượng, ép buộc database phải cập nhật dữ liệu bẩn.
- **Cách phát hiện:**
  - Bộ kiểm định chất lượng phát hiện thông qua expectation `refund_no_stale_14d_window` (FAILED).
  - Bộ kiểm tra truy xuất ngữ nghĩa phát hiện qua keyword-match checking: `hits_forbidden` chuyển thành `yes` đối với câu hỏi về chính sách hoàn trả.

---

## 5. Hạn chế & việc chưa làm

- Model embedding mặc định `all-MiniLM-L6-v2` hoạt động tối ưu trên tiếng Anh nhưng kém hiệu quả trong việc xếp hạng các câu hỏi ngữ nghĩa thuần Việt (ví dụ: câu hỏi về P1 escalation). Trong tương lai cần nâng cấp lên mô hình đa ngôn ngữ như `paraphrase-multilingual-MiniLM-L12-v2` hoặc Cohere/OpenAI embeddings.
