# Báo Cáo Cá Nhân — Lab Day 10: Data Pipeline & Observability

**Họ và tên:** Pham Duy Thai  
**Vai trò:** Ingestion / Raw Owner  
**Ngày nộp:** 2026-06-10  

---

## 1. Tôi phụ trách phần nào?

Tôi phụ trách vai trò Ingestion / Raw Owner cho dự án Day 10. Nhiệm vụ cụ thể của tôi bao gồm phân tích cấu trúc tệp dữ liệu nguồn thô [policy_export_dirty.csv](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/data/raw/policy_export_dirty.csv), quản lý việc tạo log và manifest tại thư mục `artifacts/`, và tổ chức cấu trúc tệp cấu hình [data_contract.yaml](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/contracts/data_contract.yaml). Tôi đã phối hợp chặt chẽ với Cleaning Owner để cung cấp cơ chế đọc tệp cấu hình động thông qua thư viện `pyyaml` trong [cleaning_rules.py](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/transform/cleaning_rules.py), đảm bảo danh sách doc_id được phép (`allowed_doc_ids`) và ngày giới hạn hiệu lực (`hr_leave_min_effective_date`) không bị hardcode trong mã nguồn Python.

---

## 2. Một quyết định kỹ thuật

Quyết định kỹ thuật quan trọng nhất của tôi là thiết kế cơ chế tải cấu hình động từ tệp [data_contract.yaml](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/contracts/data_contract.yaml) trực tiếp vào bộ lọc của [cleaning_rules.py](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/transform/cleaning_rules.py). Điều này giúp hệ thống đạt tiêu chuẩn Distinction bằng cách tránh hardcode ngày cutoff `"2026-01-01"` và danh sách allowlist. Lợi ích của phương pháp này là khi có tài liệu mới được thêm vào (như `access_control_sop`), chúng tôi chỉ cần cập nhật hợp đồng dữ liệu YAML mà không cần can thiệp vào mã nguồn Python của pipeline, hạn chế tối đa rủi ro gây lỗi logic trong quá trình vận hành thực tế.

---

## 3. Một lỗi hoặc anomaly đã xử lý

Trong quá trình chạy thử nghiệm đầu tiên, câu hỏi đánh giá số 10 (`gq_d10_10` liên quan đến quyền truy cập Admin Level 4) đã thất bại vì mô hình không tìm thấy dữ liệu từ nguồn `access_control_sop`. Tôi đã tiến hành chẩn đoán bằng cách kiểm tra tệp cách ly `quarantine_*.csv` gần nhất và phát hiện toàn bộ các dòng thuộc tài liệu này bị đánh dấu lỗi `unknown_doc_id`. Nguyên nhân là do tệp thô chứa dữ liệu phân quyền nhưng allowlist trong code chưa đăng ký `access_control_sop`. Tôi đã xử lý bằng cách cập nhật danh sách `allowed_doc_ids` trong tệp [data_contract.yaml](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/contracts/data_contract.yaml). Sau khi chạy lại pipeline, dữ liệu đã được nạp thành công (ghi nhận `ac_rows=6` trong log) và câu hỏi 10 đã vượt qua kiểm tra với trạng thái OK.

---

## 4. Bằng chứng trước / sau

Dưới đây là so sánh kết quả truy vấn đối với câu hỏi hoàn trả (`q_refund_window`) được trích xuất từ tệp báo cáo đánh giá:

- **Trước khi sửa đổi (từ tệp [after_inject_bad.csv](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/artifacts/eval/after_inject_bad.csv) - run_id: `inject-bad`):**
  `q_refund_window,Khách hàng có bao nhiêu ngày để yêu cầu hoàn tiền...,policy_refund_v4,Yêu cầu hoàn tiền được chấp nhận trong vòng 14 ngày...,yes,yes,yes,3`
- **Sau khi sửa đổi (từ tệp [eval_after_fix.csv](file:///Users/phamduythai/Downloads/Lecture-Day-08-09-10/day10/lab/artifacts/eval/eval_after_fix.csv) - run_id: `clean-run`):**
  `q_refund_window,Khách hàng có bao nhiêu ngày để yêu cầu hoàn tiền...,policy_refund_v4,Yêu cầu hoàn tiền được chấp nhận trong vòng 7 ngày làm việc...,yes,no,yes,3`

*Nhận xét:* Cột `hits_forbidden` đã chuyển từ `yes` sang `no`, chứng tỏ dữ liệu stale 14 ngày đã được làm sạch hoàn toàn khỏi cơ sở dữ liệu.

---

## 5. Cải tiến tiếp theo

Nếu có thêm 2 giờ, tôi sẽ tích hợp thư viện Great Expectations hoàn chỉnh thay vì bộ kiểm tra custom. Điều này sẽ giúp tạo ra các báo cáo trực quan dưới dạng HTML tĩnh tự động và gửi thông báo trực tiếp qua Webhook đến Slack của đội ngũ vận hành khi có bất kỳ sự cố expectations nào xảy ra ở chế độ thời gian thực.
