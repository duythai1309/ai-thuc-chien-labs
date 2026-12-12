# Runbook — Lab Day 10 (incident tối giản)

Tài liệu hướng dẫn xử lý sự cố chất lượng dữ liệu tri thức và trễ hạn (Freshness Breach) cho CS & IT Helpdesk Agent.

---

## Symptom

- CS Agent hoặc người dùng phản hồi rằng trợ lý trả lời sai thông tin chính sách hoàn tiền (ví dụ: vẫn hiển thị thời hạn hoàn trả là "14 ngày làm việc" thay vì "7 ngày").
- Trợ lý không thể cung cấp câu trả lời về quy trình phân quyền truy cập Admin Level 4 (thiếu thông tin từ `access_control_sop`).
- Nhân viên nhận được thông tin sai lệch về phép năm (10 ngày thay vì 12 ngày phép năm).

---

## Detection

Sự cố được phát hiện tự động qua các kênh:
1. **Freshness Alert:** Công cụ giám sát báo động đỏ (FAIL) khi chênh lệch thời gian giữa hệ thống nguồn và thời gian hiện tại vượt quá 24 giờ (`freshness_check=FAIL`).
2. **Quality Validation Failed:** Pipeline tự động dừng chạy (HALT) và log ghi nhận lỗi kiểm định chất lượng:
   - `expectation[refund_no_stale_14d_window] FAIL` (phát hiện chính sách hoàn tiền cũ lọt qua làm sạch).
   - `expectation[access_control_sop_exists] FAIL` (phát hiện thiếu nguồn dữ liệu phân quyền truy cập).
3. **Retrieval Eval Alert:** Công cụ đánh giá tự động ghi nhận chỉ số `hits_forbidden=yes` hoặc `contains_expected=no`.

---

## Diagnosis

Khi có báo động, kỹ sư trực ca thực hiện theo các bước sau để chẩn đoán nguyên nhân:

| Bước | Việc làm | Kết quả mong đợi |
|------|----------|------------------|
| 1 | Kiểm tra file manifest gần nhất: `artifacts/manifests/manifest_*.json` | Kiểm tra xem pipeline có chạy thành công không (`PIPELINE_OK`), `latest_exported_at` có bị cũ không. |
| 2 | Mở file cách ly: `artifacts/quarantine/quarantine_*.csv` | Kiểm tra cột `reason` để xem các bản ghi quan trọng có bị cách ly do lỗi định dạng hay trùng lặp không. |
| 3 | Kiểm tra log của lần chạy pipeline: `artifacts/logs/run_*.log` | Xác định xem expectation nào bị FAIL dẫn đến HALT pipeline. |
| 4 | Chạy kiểm thử truy xuất: `python eval_retrieval.py` | Kiểm tra xem các câu hỏi mẫu có trích xuất đúng `top1_doc_id` mong muốn không. |

---

## Mitigation

1. **Rollback Dữ liệu:** Nếu dữ liệu mới chạy bị lỗi làm sai lệch câu trả lời, tiến hành chạy lại pipeline với file raw backup sạch trước đó để khôi phục index tri thức ổn định.
2. **Cập nhật Allowlist:** Nếu phát hiện nguồn dữ liệu hợp lệ bị cách ly do lỗi `unknown_doc_id` (ví dụ: `access_control_sop`), lập tức bổ sung doc_id đó vào file cấu hình [data_contract.yaml](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/contracts/data_contract.yaml) và chạy lại pipeline.
3. **Chạy Force Update:** Nếu dữ liệu bị stale do trễ giờ xuất nhưng nội dung vẫn chính xác, cập nhật tạm thời `FRESHNESS_SLA_HOURS` trong file `.env` lên giá trị lớn hơn để khôi phục trạng thái PASS của monitor cho đến khi hệ thống nguồn xuất dữ liệu mới.

---

## Prevention

1. **Thiết lập CI/CD Quality Gateway:** Tích hợp bộ expectations kiểm tra dữ liệu sạch vào quy trình CI/CD. Bất kỳ sự thay đổi dữ liệu nào làm fail expectations có severity `halt` sẽ tự động hủy deploy (abort deployment).
2. **Cảnh báo độ mới ở cả 2 đầu (Ingest & Publish):** Tích hợp cảnh báo Telegram/Slack khi `exported_at` của dữ liệu xuất xưởng bị trễ hạn so với đồng hồ thời gian thực (Real-time).
3. **Đồng bộ hóa phiên bản:** Thắt chặt Data Contract giữa team cung cấp dữ liệu nguồn (HR, CS) và team phát triển AI Agent nhằm đồng bộ các thay đổi về cấu trúc tri thức trước khi xuất bản.
