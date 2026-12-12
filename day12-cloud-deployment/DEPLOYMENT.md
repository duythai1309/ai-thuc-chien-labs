# Deployment Information

## Public URL
`https://day12-cloud-production-production.up.railway.app` *(Thay đổi URL này thành URL thực tế của bạn sau khi deploy)*

## Platform
Railway

## Test Commands

### 1. Health Check (Liveness Probe)
```bash
curl -i https://day12-cloud-production-production.up.railway.app/health
```
**Expected Response:**
```json
{
  "status": "ok",
  "version": "1.0.0",
  "environment": "production",
  "uptime_seconds": 124.5,
  "total_requests": 1,
  "checks": {
    "llm": "mock"
  },
  "timestamp": "2026-06-12T07:30:00.000000Z"
}
```

### 2. Readiness Check
```bash
curl -i https://day12-cloud-production-production.up.railway.app/ready
```
**Expected Response:**
```json
{
  "ready": true
}
```

### 3. API Query (Without API Key - Expect 401)
```bash
curl -i -X POST https://day12-cloud-production-production.up.railway.app/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Hello"}'
```
**Expected Response:** `401 Unauthorized`

### 4. API Query (With Valid API Key - Expect 200)
```bash
curl -i -X POST https://day12-cloud-production-production.up.railway.app/ask \
  -H "X-API-Key: production-key-change-me" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is Docker?"}'
```
**Expected Response:**
```json
{
  "question": "What is Docker?",
  "answer": "Mock LLM response to: What is Docker?",
  "model": "gpt-4o-mini",
  "timestamp": "2026-06-12T07:31:00.000000Z"
}
```

### 5. API Query (Exceeding Rate Limit)
Chạy lệnh sau 25 lần liên tục:
```bash
for i in {1..25}; do 
  curl -X POST https://day12-cloud-production-production.up.railway.app/ask \
    -H "X-API-Key: production-key-change-me" \
    -H "Content-Type: application/json" \
    -d '{"question": "Hello"}'
done
```
**Expected Response (after 20 requests):** `429 Too Many Requests`

---

## Environment Variables Configured on Railway
- `PORT`: `8000` *(Tự động inject bởi Railway)*
- `ENVIRONMENT`: `production`
- `AGENT_API_KEY`: `production-key-change-me`
- `OPENAI_API_KEY`: `sk-example-key` *(Để trống nếu sử dụng mock LLM)*
- `RATE_LIMIT_PER_MINUTE`: `20`
- `DAILY_BUDGET_USD`: `5.0`

---

## Screenshots
Vui lòng lưu các hình ảnh chụp màn hình tương ứng vào thư mục `screenshots/` và cập nhật các đường dẫn dưới đây:
- **Deployment dashboard**: [dashboard.png](screenshots/dashboard.png)
- **Service running logs**: [running.png](screenshots/running.png)
- **Test results (curl outputs)**: [test.png](screenshots/test.png)
