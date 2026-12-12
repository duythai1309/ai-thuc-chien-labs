# Kiến trúc pipeline — Lab Day 10

**Nhóm:** CS & IT Helpdesk Data Team  
**Cập nhật:** 2026-06-10

---

## 1. Sơ đồ luồng

```mermaid
graph TD
    A[Raw Export: policy_export_dirty.csv] --> B[Ingest CSV]
    B --> C[Transform / Cleaning Rules]
    C -->|Bản ghi lỗi / Cũ / Trùng| D[Quarantine Area: quarantine.csv]
    C -->|Bản ghi chuẩn / Sạch| E[Cleaned CSV: cleaned.csv]
    E --> F[Quality Check: Expectation Suite]
    F -->|Thất bại severity=halt| G[Pipeline HALT]
    F -->|Đạt yêu cầu| H[Embed / Publish: ChromaDB]
    H --> I[Monitoring: Freshness Check]
    H --> J[Serving Layer: Day 08/09 Agents]
```

- **Run ID:** Được sinh tự động từ timestamp của hệ thống hoặc chỉ định qua tham số `--run-id`. Ghi nhận trên tất cả các log, manifest và metadata của vector DB.
- **Freshness Check:** Đo tại thời điểm kết thúc quy trình xuất bản (publish), tính độ trễ dựa trên khoảng chênh lệch giữa `latest_exported_at` của dữ liệu và thời gian hiện tại của hệ thống.
- **Quarantine:** Lưu giữ toàn bộ các bản ghi không đạt điều kiện làm sạch tại `artifacts/quarantine/` để phục vụ chẩn đoán lỗi.

---

## 2. Ranh giới trách nhiệm

| Thành phần | Input | Output | Owner nhóm |
|------------|-------|--------|--------------|
| Ingest | `data/raw/policy_export_dirty.csv` | List các Dict chứa dữ liệu thô | Ingestion Owner |
| Transform | List các Dict thô, Data Contract YAML | List các Dict sạch + List các Dict cách ly | Cleaning Owner |
| Quality | List các Dict sạch | Kết quả kiểm định (Expectation Results), trạng thái Halt | Quality Owner |
| Embed | List các Dict sạch, run_id | Collection ChromaDB cập nhật mới | Embed Owner |
| Monitor | File Manifest JSON | Trạng thái Freshness (PASS/WARN/FAIL), Alert cảnh báo | Monitoring Owner |

---

## 3. Idempotency & rerun

- **Cơ chế Idempotent:** Quy trình cập nhật Vector DB sử dụng phương thức `upsert()` dựa trên khóa định danh duy nhất `chunk_id` (được hash cố định từ `doc_id`, `chunk_text`, và sequence number `seq`). Rerun nhiều lần với cùng một bộ dữ liệu sạch sẽ chỉ cập nhật/ghi đè bản ghi cũ mà không làm trùng lặp hay phình dung lượng lưu trữ.
- **Xử lý bản ghi cũ (Pruning):** Hệ thống sẽ quét toàn bộ collection trong ChromaDB, so sánh danh sách ID hiện tại với các ID vừa được làm sạch trong run mới nhất, tự động xóa (delete) các ID lạc hậu để đảm bảo cơ sở dữ liệu không bị trộn lẫn thông tin cũ (stale context).

---

## 4. Liên hệ Day 09

- Pipeline này đóng vai trò cung cấp cơ sở dữ liệu tri thức sạch cho các Retrieval Agent của Day 09.
- Thay vì truy cập trực tiếp vào các file text thô dễ gây ra lỗi sai phiên bản, các agent của Day 09 sẽ kết nối trực tiếp đến collection `day10_kb` trong ChromaDB để lấy thông tin. Dữ liệu này đã được đảm bảo tính đồng nhất về thời gian hiệu lực và dọn sạch các từ lặp hay tiền tố gây nhiễu cho mô hình LLM.

---

## 5. Rủi ro đã biết

- **Thay đổi định dạng xuất dữ liệu từ nguồn:** Nếu các hệ thống nguồn thay đổi định dạng ngày hiệu lực hoặc tên cột không khớp schema, pipeline sẽ tự động đẩy toàn bộ dữ liệu vào vùng Quarantine. Cần thiết lập cảnh báo chủ động khi tỷ lệ bản ghi bị cách ly đột ngột tăng cao.
- **Khóa trùng lặp sequence (seq):** Nếu thứ tự dữ liệu nguồn thay đổi, hash ID có thể thay đổi dẫn đến việc ChromaDB xóa và tạo lại bản ghi. Dù không gây sai lệch thông tin nhưng sẽ làm tăng tải cho quy trình re-indexing.
