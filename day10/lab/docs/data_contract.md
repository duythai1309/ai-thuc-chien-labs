# Data contract — Lab Day 10

> Đặc tả hợp đồng dữ liệu cho quy trình ETL tri thức CS & IT Helpdesk.

---

## 1. Nguồn dữ liệu (source map)

| Nguồn | Phương thức ingest | Failure mode chính | Metric / alert |
|-------|-------------------|-------------------|----------------|
| `policy_refund_v4` | CSV Export | Chứa thông tin hoàn tiền stale 14 ngày | Tỷ lệ sửa đổi từ khóa hoàn trả / Alert E3 |
| `sla_p1_2026` | CSV Export | Thiếu trường ngày hiệu lực hoặc sai format | Tỷ lệ dòng missing date / Alert E2, E5 |
| `it_helpdesk_faq` | CSV Export | Các bản ghi bị lặp text | Số bản ghi trùng lặp cách ly |
| `hr_leave_policy` | CSV Export | Xung đột phiên bản chính sách cũ (10 phép năm) | Tỷ lệ bản ghi stale phép năm bị loại |
| `access_control_sop` | CSV Export | Nguồn mới chưa được đăng ký trong allowlist | Alert E9 (phát hiện nguồn trống) |

---

## 2. Schema cleaned

| Cột | Kiểu | Bắt buộc | Ghi chú |
|-----|------|----------|---------|
| `chunk_id` | string | Có | Hash định danh duy nhất ổn định: `[doc_id]_[seq]_[hash]` |
| `doc_id` | string | Có | Tên tài liệu chuẩn hóa, phải nằm trong allowlist của Data Contract |
| `chunk_text` | string | Có | Nội dung tri thức đã làm sạch nhiễu và từ lặp (min_length: 8) |
| `effective_date` | date | Có | Ngày hiệu lực của tài liệu định dạng ISO YYYY-MM-DD |
| `exported_at` | datetime | Có | Thời điểm trích xuất dữ liệu từ nguồn hệ thống |

---

## 3. Quy tắc quarantine vs drop

- **Quy tắc Quarantine (Cách ly):** Toàn bộ các bản ghi không đạt kiểm định (sai định dạng ngày, doc_id lạ, thiếu nội dung, trùng lặp...) sẽ **KHÔNG** bị Drop (xóa bỏ) trực tiếp. Thay vào đó, chúng được ghi nhận kèm nguyên nhân lỗi (`reason`) vào file `quarantine_*.csv` tại thư mục `artifacts/quarantine/`.
- **Merge & Approve:** Kỹ sư dữ liệu phụ trách (Data Engineer) sẽ kiểm tra thư mục Quarantine hàng ngày. Nếu phát hiện do lỗi xuất dữ liệu từ nguồn hoặc do allowlist cấu hình thiếu (ví dụ trường hợp `access_control_sop` bị cách ly ban đầu), Data Engineer sẽ cập nhật lại file cấu hình [data_contract.yaml](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/contracts/data_contract.yaml) và kích hoạt chạy lại pipeline.

---

## 4. Phiên bản & canonical

- **Source of truth:** Chính sách hoàn tiền hiện hành là phiên bản `v4` (quy định tối đa 7 ngày làm việc). Các bản ghi tham chiếu đến phiên bản cũ hơn hoặc ghi nhận sai số ngày sẽ được tự động sửa đổi hoặc cách ly.
- **Ngày hiệu lực HR:** Chỉ chấp nhận chính sách nghỉ phép của HR có hiệu lực từ ngày `2026-01-01` trở đi (bản HR 2026 quy định 12 ngày phép năm cho nhân viên dưới 3 năm kinh nghiệm). Mọi bản ghi tham chiếu đến bản 2025 (10 ngày phép năm) đều bị coi là stale dữ liệu và bị đưa vào vùng Quarantine.
