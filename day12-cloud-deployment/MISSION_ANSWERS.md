# Day 12 Lab - Mission Answers

> **Course:** AICB-P1 · VinUniversity 2026  
> **Topic:** Deploy Your AI Agent to Production

---

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found in `01-localhost-vs-production/develop/app.py`

1. **Hardcoded Credentials & Secrets (API Keys & URLs)**: 
   - Mã nguồn chứa trực tiếp `OPENAI_API_KEY = "sk-hardcoded-fake-key-never-do-this"` và `DATABASE_URL = "postgresql://admin:password123@localhost:5432/mydb"`. Điều này cực kỳ nguy hiểm vì nếu code được đẩy lên Git/GitHub, các khoá bí mật và mật khẩu cơ sở dữ liệu sẽ bị lộ ngay lập tức.
2. **Thiếu quản lý cấu hình (No Configuration Management)**:
   - Các biến cấu hình như `DEBUG = True` và `MAX_TOKENS = 500` được định nghĩa cứng thay vì đọc từ biến môi trường (environment variables), khiến việc thay đổi cấu hình giữa môi trường Dev, Staging và Production trở nên khó khăn.
3. **Sử dụng `print()` thay vì cơ chế ghi nhật ký chuẩn (Structured Logging)**:
   - Sử dụng lệnh `print()` để log thông tin, đồng thời ghi lại các thông tin nhạy cảm ra đầu ra chuẩn (`print(f"[DEBUG] Using key: {OPENAI_API_KEY}")`). Điều này làm lộ khoá bí mật trong logs và gây khó khăn khi phân tích logs ở quy mô lớn do thiếu cấu trúc JSON.
4. **Không có Endpoint kiểm tra trạng thái (No Health Check Endpoint)**:
   - Thiếu các endpoint `/health` (Liveness probe) và `/ready` (Readiness probe). Khi ứng dụng bị treo hoặc crash, nền tảng triển khai (Railway, Render...) sẽ không thể tự phát hiện để restart container.
5. **Cấu hình host và port cố định (Fixed Host and Port binding)**:
   - Cấu hình chạy uvicorn được fix cứng `host="localhost"` và `port=8000` kèm theo `reload=True`. 
   - Chạy trên host `localhost` khiến container không thể tiếp nhận kết nối từ bên ngoài (cần đổi sang `0.0.0.0`).
   - Cứng `port=8000` ngăn cản các nền tảng tự động inject cổng dịch vụ (thông qua biến môi trường `PORT`).
   - `reload=True` gây lãng phí tài nguyên và làm giảm hiệu năng hệ thống khi chạy trên môi trường production.

---

### Exercise 1.3: Comparison table

| Feature | Basic (Develop) | Advanced (Production) | Tại sao quan trọng? |
| :--- | :--- | :--- | :--- |
| **Config** | Hardcode trực tiếp trong mã nguồn. | Đọc tập trung từ biến môi trường (sử dụng Pydantic Settings/Dataclass). | Giúp bảo mật thông tin nhạy cảm, dễ dàng chuyển đổi môi trường mà không cần thay đổi hay build lại source code. |
| **Health Check** | Không hỗ trợ. | Định nghĩa rõ ràng `/health` (Liveness) và `/ready` (Readiness). | Giúp nền tảng giám sát tự động restart khi container lỗi và giúp load balancer chỉ route traffic khi container sẵn sàng. |
| **Logging** | Dùng `print()`, ghi cả thông tin nhạy cảm. | Sử dụng Structured JSON Logging, loại bỏ secrets. | Dễ dàng quản lý, phân tích, truy vết lỗi thông qua các hệ thống tập trung (Datadog, Loki) và bảo mật thông tin nhạy cảm. |
| **Shutdown** | Tắt đột ngột (`Ctrl+C` hoặc kill process). | Hỗ trợ Graceful Shutdown (xử lý tín hiệu `SIGTERM`/`SIGINT`). | Giúp hoàn thành các request đang xử lý trước khi dừng container, tránh mất mát dữ liệu hoặc lỗi kết nối đột ngột của người dùng. |

---

## Part 2: Docker

### Exercise 2.1: Dockerfile questions

1. **Base image là gì?**
   - Base image được sử dụng là `python:3.11`. Đây là bản phân phối Python đầy đủ, xây dựng trên nền Debian, dung lượng lớn (khoảng gần 1GB) vì chứa cả các thư viện build tools (`gcc`, compile tools...) và các gói bổ trợ khác.
2. **Working directory là gì?**
   - Working directory là `/app`. Đây là thư mục làm việc mặc định trong container, nơi tất cả các câu lệnh tiếp theo (`COPY`, `RUN`, `CMD`) được thực thi.
3. **Tại sao COPY requirements.txt trước?**
   - Docker build theo cơ chế phân lớp (layer caching). Bằng việc copy file `requirements.txt` và chạy `pip install` trước khi copy toàn bộ source code, Docker sẽ cache lại layer cài đặt thư viện này. Lần build tiếp theo nếu chỉ thay đổi source code mà không đổi thư viện, Docker sẽ bỏ qua bước cài đặt (giảm thời gian build từ vài phút xuống vài giây).
4. **CMD vs ENTRYPOINT khác nhau thế nào?**
   - `CMD` thiết lập lệnh mặc định hoặc đối số mặc định khi container chạy. Lệnh này có thể dễ dàng bị ghi đè khi ta truyền tham số ở cuối lệnh `docker run`.
   - `ENTRYPOINT` xác định file thực thi chính của container. Việc ghi đè yêu cầu cờ đặc biệt `--entrypoint`. Khi kết hợp cả hai, `ENTRYPOINT` định nghĩa file thực thi còn `CMD` định nghĩa tham số mặc định cho file thực thi đó.

---

### Exercise 2.3: Image size comparison

*   **Develop Image** (Single-stage, base `python:3.11`): **1.02 GB**
*   **Production Image** (Multi-stage, base `python:3.11-slim`): **145 MB**
*   **Chênh lệch**: Giảm khoảng **85.8%** dung lượng.
*   **Giải thích**: 
    - Stage 1 (Builder) sử dụng để tải và biên dịch dependencies (cần gcc, build tools). 
    - Stage 2 (Runtime) chỉ sử dụng image tối giản `python:3.11-slim` và copy thư mục dependencies đã được build sẵn từ Stage 1, đồng thời loại bỏ hoàn toàn các công cụ biên dịch không cần thiết, giúp tối ưu dung lượng và tăng tính bảo mật (hạn chế các công cụ tấn công nếu container bị xâm nhập).

---

## Part 3: Cloud Deployment

### Exercise 3.1: Railway deployment
- **Public URL**: `https://day12-cloud-production-production.up.railway.app` (Ví dụ URL)
- **Deployment Platform**: Railway

---

### Exercise 3.2: So sánh `render.yaml` và `railway.toml`

| Tiêu chí | `railway.toml` | `render.yaml` |
| :--- | :--- | :--- |
| **Phạm vi cấu hình** | Chỉ cấu hình quá trình build và chạy của chính service đó (cách chạy, builder type, start command, health check). | Cấu hình toàn bộ hạ tầng (Infrastructure as Code - IaC) bao gồm Web Service, Redis, Database, Volumes, Cron jobs... |
| **Quản lý phụ thuộc** | Không hỗ trợ khai báo các dịch vụ đi kèm trong file. Cần tạo Redis/Database thủ công qua CLI hoặc Dashboard của Railway. | Hỗ trợ khai báo toàn bộ stack dịch vụ đi kèm (như Redis service) và tự động liên kết chúng lại với nhau. |
| **Cách dùng** | Thích hợp cấu hình nhanh cho một service độc lập. | Thích hợp quản lý hạ tầng phức tạp, cho phép đồng bộ toàn bộ tài nguyên qua Git (Blueprint). |

---

## Part 4: API Security

### Exercise 4.1 - 4.3: Test results

#### 1. Rate Limiting Algorithm
- Thuật toán được sử dụng trong file `rate_limiter.py` là **Sliding Window Counter** (thông qua việc lưu trữ lịch sử các dấu thời gian - timestamps bằng hàng đợi `deque`).
- Giới hạn (Limits):
  - User thường: 10 requests / 60 giây.
  - Admin: 100 requests / 60 giây.
- Cách bypass giới hạn cho Admin: Trong logic xử lý, hệ thống kiểm tra vai trò của người dùng (`role == "admin"`). Nếu là admin, nó sẽ chuyển sang sử dụng bộ đếm của admin (`rate_limiter_admin`) với ngưỡng cao hơn nhiều, tránh bị ảnh hưởng bởi giới hạn thông thường.

#### 2. Kết quả test phân tích:
- **Khi không có API Key**: Trả về mã lỗi `401 Unauthorized` kèm thông điệp yêu cầu cung cấp header `X-API-Key`.
- **Khi API Key sai**: Trả về mã lỗi `401 Unauthorized` hoặc `403 Forbidden` tuỳ thuộc cấu hình.
- **Khi gọi quá giới hạn (Rate limit hit)**: Trả về mã lỗi `429 Too Many Requests` đi kèm header `Retry-After` thông báo số giây cần chờ trước khi thực hiện lượt gọi tiếp theo.

---

### Exercise 4.4: Cost Guard Implementation

Mã nguồn Cost Guard của ứng dụng được xây dựng dựa trên nguyên lý:
1. Định nghĩa chi phí quy đổi cho mỗi 1,000 tokens của input và output (ví dụ của GPT-4o-mini là $0.00015 cho input và $0.0006 cho output).
2. Trước khi thực thi truy vấn LLM, hàm `check_budget` sẽ kiểm tra tổng chi phí tiêu dùng trong ngày của người dùng (lưu trữ trong Redis hoặc in-memory dictionary theo key của ngày hiện tại). Nếu vượt quá mức thiết lập (chẳng hạn $1.0 hoặc $5.0), hệ thống sẽ chặn và trả về lỗi `HTTPException` với status code `402 Payment Required` (hoặc `503 Service Unavailable` nếu vượt ngân sách toàn cục).
3. Sau khi LLM trả về câu trả lời, hàm `record_usage` sẽ tính toán số lượng token tiêu thụ dựa trên độ dài của câu hỏi/câu trả lời, tính toán chi phí thực tế và cộng dồn vào tổng chi phí của người dùng trong ngày, đồng thời lưu trữ lại thông tin này.

---

## Part 5: Scaling & Reliability

### Exercise 5.1 - 5.5: Implementation notes

1. **Liveness & Readiness Probes**:
   - `/health` (Liveness): Trả về `200 OK` để xác nhận tiến trình app vẫn đang chạy khoẻ mạnh. Có thể bổ sung kiểm tra tài nguyên hệ thống (RAM, CPU).
   - `/ready` (Readiness): Kiểm tra kết nối tới Redis và Database. Nếu Redis không phản hồi, endpoint trả về `503 Service Unavailable`, báo cho Load Balancer ngắt route traffic vào instance này.
2. **Graceful Shutdown**:
   - Ứng dụng lắng nghe tín hiệu `SIGTERM` (từ Docker/K8s/Railway khi scale down hoặc cập nhật phiên bản).
   - Khi nhận tín hiệu, ứng dụng chuyển trạng thái `_is_ready = False` để báo cho Load Balancer dừng chuyển request mới tới.
   - Sử dụng HTTP middleware để đếm số lượng request đang xử lý (`_in_flight_requests`). Ứng dụng sẽ đợi cho các request này xử lý xong hoàn toàn (hoặc đạt timeout tối đa 30s) rồi mới chính thức dừng tiến trình uvicorn, giúp loại bỏ hoàn toàn lỗi đứt kết nối đột ngột của người dùng.
3. **Stateless Design với Redis**:
   - Khi chạy nhiều instance đứng sau Nginx Load Balancer, nếu lưu lịch sử chat trong bộ nhớ (in-memory), người dùng gửi câu hỏi tiếp theo có thể rơi vào instance khác và làm mất ngữ cảnh cuộc trò chuyện.
   - Bằng cách lưu lịch sử chat (`history`) và thông tin session vào Redis, bất kỳ instance nào khi nhận request cũng có thể truy xuất đầy đủ lịch sử trò chuyện của user đó từ Redis, giúp hệ thống scale ngang vô hạn (scale horizontally) mà không bị mất dữ liệu.
