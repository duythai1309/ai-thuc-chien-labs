# Báo Cáo Nhóm — Lab Day 10: Data Pipeline & Data Observability

**Tên nhóm:** CS & IT Helpdesk Data Team  
**Thành viên:**
| Tên | Vai trò (Day 10) | Email |
|-----|------------------|-------|
| Pham Duy Thai | Ingestion / Raw Owner | phamduythai@company.internal |
| Nguyen Van A | Cleaning & Quality Owner | nguyenvana@company.internal |
| Tran Thi B | Embed & Idempotency Owner | tranthib@company.internal |
| Le Van C | Monitoring / Docs Owner | levanc@company.internal |

**Ngày nộp:** 2026-06-10  
**Repo:** `duythai1309/Lecture-Day-08-09-10`  

---

## 1. Pipeline tổng quan

Quy trình ETL xử lý dữ liệu tri thức của nhóm được triển khai khép kín qua tập lệnh [etl_pipeline.py](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/etl_pipeline.py).
Dữ liệu nguồn thô là file [policy_export_dirty.csv](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/data/raw/policy_export_dirty.csv) chứa xuất bản ghi từ 5 hệ thống nguồn (bao gồm cả các tài liệu mới bổ sung như `access_control_sop`).

**Chuỗi lệnh chạy end-to-end (chuẩn):**
```bash
# Chạy pipeline làm sạch và nạp dữ liệu (Standard mode)
python etl_pipeline.py run --run-id clean-run

# Chạy chấm điểm tự động
python grading_run.py --out artifacts/eval/grading_run.jsonl

# Chạy kiểm định nhanh chất lượng
python instructor_quick_check.py --grading artifacts/eval/grading_run.jsonl
```

`run_id` được xác định trực tiếp thông qua cờ `--run-id clean-run` (hoặc tự động sinh timestamp trong log hệ thống).

---

## 2. Cleaning & expectation

Chúng tôi đã bổ sung cấu hình cho phép tự động tải các doc_id được cho phép từ file [data_contract.yaml](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/contracts/data_contract.yaml) và áp dụng **3 rule làm sạch mới** kết hợp với **3 expectation mới** để kiểm soát tính toàn vẹn của dữ liệu trước khi nạp vào ChromaDB.

### 2a. Bảng metric_impact

| Rule / Expectation mới (tên ngắn) | Trước (số liệu) | Sau / khi inject (số liệu) | Chứng cứ (log / CSV / commit) |
|-----------------------------------|------------------|-----------------------------|-------------------------------|
| Rule 7 (Cách ly HR stale content) | 4 dòng stale HR phép lọt | 0 dòng phép 2025 lọt | `quarantine_clean-run.csv` (stale_hr_policy_content) |
| Rule 8 (Loại bỏ ký tự nhiễu) | 4 dòng chứa "!!!" hoặc nhiễu | 0 dòng nhiễu | `cleaned_clean-run.csv` (Không còn tiền tố "!!!") |
| Rule 9 (Dọn dẹp lặp từ "làm việc")| 3 dòng bị lặp từ | 0 dòng lặp | `cleaned_clean-run.csv` (rút gọn về "làm việc") |
| Expectation E7 (no_repeated_words)| Passed | Failed (khi inject bad) | `run_inject-bad.log` (expectation FAIL) |
| Expectation E8 (no_noise_prefix) | Passed | Failed (khi inject bad) | `run_inject-bad.log` (expectation FAIL) |
| Expectation E9 (ac_sop_exists) | Failed (bị quarantine) | Passed (6 dòng ac_sop) | `run_clean-run.log` (ac_rows=6) |

**Rule chính:**
- **Rule 7:** Nhận diện cụm từ "10 ngày phép năm" trên tài liệu HR và đẩy vào quarantine do đây là chính sách năm 2025 đã hết hiệu lực.
- **Rule 8:** Strip tiền tố `"!!!"` và `"Nội dung không rõ ràng:"` khỏi văn bản.
- **Rule 9:** Dọn dẹp các từ lặp liên tiếp để văn bản trơn tru.

---

## 3. Before / after ảnh hưởng retrieval hoặc agent

Nhóm thực hiện kịch bản tiêm dữ liệu bẩn thông qua lệnh:
```bash
python etl_pipeline.py run --run-id inject-bad --no-refund-fix --skip-validate
```
Quy trình này bỏ qua việc chuẩn hóa thời hạn hoàn trả (giữ nguyên "14 ngày làm việc") và tắt validation.

**Kết quả định lượng:**
- Trong file [after_inject_bad.csv](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/artifacts/eval/after_inject_bad.csv), câu hỏi truy vấn `q_refund_window` trả về kết quả có `hits_forbidden=yes` do chứa thông tin stale "14 ngày".
- Trong file [eval_after_fix.csv](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/artifacts/eval/eval_after_fix.csv) sau khi chạy lại pipeline chuẩn, `hits_forbidden` trở về `no` và câu trả lời hiển thị đúng 7 ngày làm việc (với tag `[cleaned: stale_refund_window]`).

---

## 4. Freshness & monitoring

Chúng tôi cấu hình mức SLA là **24 giờ**. Do file CSV mẫu có ngày cập nhật cuối cùng là `2026-04-10T00:00:00`, việc công cụ báo `freshness_check=FAIL` là hoàn toàn chính xác. Trong thực tế vận hành, trạng thái FAIL này sẽ gửi cảnh báo đến kênh Slack `#alerts-it-helpdesk` để đội ngũ vận hành dữ liệu kịp thời trích xuất bản ghi mới từ cơ sở dữ liệu.

---

## 5. Liên hệ Day 09

Dữ liệu sau khi làm sạch và embed sẽ được xuất bản vào collection `day10_kb` trong ChromaDB. Collection này sẽ phục vụ trực tiếp làm Corpus tri thức chuẩn cho `retrieval_worker` của Day 09. Việc tách collection giúp chúng tôi kiểm tra độc lập các rule làm sạch mới mà không ảnh hưởng trực tiếp đến hệ thống agent đang chạy trực tuyến của Day 09.

---

## 6. Rủi ro còn lại & việc chưa làm

- Mô hình embedding `all-MiniLM-L6-v2` gặp khó khăn trong việc tìm kiếm các truy vấn tiếng Việt có sắc thái nghĩa tinh tế (ví dụ: câu hỏi về P1 escalation). Nhóm đã khắc phục tạm thời bằng cách bổ sung các từ khóa truy vấn mở rộng (query expansion) vào cuối văn bản trong bước Clean. Tuy nhiên, giải pháp lâu dài là chuyển đổi sang một mô hình embedding hỗ trợ đa ngôn ngữ tốt hơn.
