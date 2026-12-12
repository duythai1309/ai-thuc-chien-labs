"""
Knowledge Base (Corpus) dùng chung cho toàn bộ hệ thống Evaluation.

Đây là "nguồn sự thật" (source of truth) mô phỏng một bộ tài liệu hỗ trợ khách hàng
của một sản phẩm SaaS. Cả hai phía dùng chung corpus này để đảm bảo việc đánh giá
Retrieval là CÓ THẬT và xác định (deterministic), không cần gọi API bên ngoài:

  - `data/synthetic_gen.py`  : tạo câu hỏi + ground-truth retrieval IDs từ corpus.
  - `agent/main_agent.py`    : retriever của Agent tìm kiếm trên chính corpus này.

Nhờ vậy Hit Rate / MRR phản ánh đúng chất lượng retriever của Agent so với
ground truth, thay vì những con số "ảo" hard-code.
"""

from typing import List, Dict

# Mỗi document là 1 "chunk" trong Vector DB giả lập.
#   id        : ID của chunk (dùng cho Retrieval Eval - Hit Rate / MRR)
#   title     : tiêu đề chunk
#   keywords  : các token đặc trưng (mô phỏng embedding bằng keyword overlap)
#   text      : nội dung chunk (context Agent trả về)
#   answer    : câu trả lời chuẩn (expected_answer / ground truth)
DOCUMENTS: List[Dict] = [
    {
        "id": "DOC-001",
        "title": "Đặt lại mật khẩu",
        "keywords": ["mật khẩu", "đặt lại", "quên", "reset", "password", "đăng nhập"],
        "text": "Để đặt lại mật khẩu, vào Cài đặt > Bảo mật > Đặt lại mật khẩu. "
                "Hệ thống gửi email chứa link reset có hiệu lực trong 30 phút.",
        "answer": "Vào Cài đặt > Bảo mật > Đặt lại mật khẩu; link reset trong email có hiệu lực 30 phút.",
    },
    {
        "id": "DOC-002",
        "title": "Xác thực hai lớp (2FA)",
        "keywords": ["2fa", "xác thực", "hai lớp", "otp", "bảo mật", "authenticator"],
        "text": "Bật 2FA tại Cài đặt > Bảo mật > Xác thực hai lớp. Hỗ trợ ứng dụng "
                "Authenticator (TOTP) và mã OTP qua SMS. Nên dùng Authenticator để an toàn hơn.",
        "answer": "Bật 2FA tại Cài đặt > Bảo mật, hỗ trợ Authenticator (TOTP) và OTP qua SMS.",
    },
    {
        "id": "DOC-003",
        "title": "Chính sách hoàn tiền",
        "keywords": ["hoàn tiền", "refund", "hủy", "trả lại", "14 ngày", "thanh toán"],
        "text": "Khách hàng được hoàn tiền 100% nếu yêu cầu trong vòng 14 ngày kể từ ngày "
                "thanh toán. Sau 14 ngày, các gói trả phí không được hoàn tiền.",
        "answer": "Hoàn tiền 100% nếu yêu cầu trong vòng 14 ngày kể từ ngày thanh toán.",
    },
    {
        "id": "DOC-004",
        "title": "Chu kỳ thanh toán",
        "keywords": ["chu kỳ", "billing", "thanh toán", "hóa đơn", "gia hạn", "hàng tháng"],
        "text": "Gói trả phí được gia hạn tự động vào cùng ngày mỗi tháng. Hóa đơn được gửi "
                "qua email trước 3 ngày. Có thể chuyển sang chu kỳ năm để tiết kiệm 20%.",
        "answer": "Gia hạn tự động hàng tháng vào cùng ngày; chuyển chu kỳ năm tiết kiệm 20%.",
    },
    {
        "id": "DOC-005",
        "title": "Các gói dịch vụ",
        "keywords": ["gói", "tier", "free", "pro", "enterprise", "nâng cấp", "tính năng"],
        "text": "Có 3 gói: Free (1 user, 1GB), Pro (10 user, 100GB), Enterprise (không giới hạn "
                "user, SSO, SLA 99.9%). Nâng cấp tại Cài đặt > Gói dịch vụ.",
        "answer": "Ba gói: Free, Pro và Enterprise; Enterprise có SSO và SLA 99.9%.",
    },
    {
        "id": "DOC-006",
        "title": "Giới hạn API",
        "keywords": ["api", "rate limit", "giới hạn", "request", "token", "quota"],
        "text": "Gói Free giới hạn 60 request/phút, Pro 600 request/phút, Enterprise tùy chỉnh. "
                "Vượt giới hạn trả về mã lỗi HTTP 429.",
        "answer": "Free 60 req/phút, Pro 600 req/phút; vượt giới hạn trả về HTTP 429.",
    },
    {
        "id": "DOC-007",
        "title": "Xóa tài khoản",
        "keywords": ["xóa", "tài khoản", "delete", "đóng", "hủy vĩnh viễn"],
        "text": "Để xóa tài khoản, vào Cài đặt > Tài khoản > Xóa tài khoản. Dữ liệu bị xóa "
                "vĩnh viễn sau 30 ngày và không thể khôi phục.",
        "answer": "Vào Cài đặt > Tài khoản > Xóa tài khoản; dữ liệu xóa vĩnh viễn sau 30 ngày.",
    },
    {
        "id": "DOC-008",
        "title": "Quyền riêng tư & Dữ liệu",
        "keywords": ["dữ liệu", "privacy", "riêng tư", "gdpr", "mã hóa", "lưu trữ"],
        "text": "Toàn bộ dữ liệu được mã hóa AES-256 khi lưu trữ và TLS 1.3 khi truyền. "
                "Chúng tôi tuân thủ GDPR và không bán dữ liệu cho bên thứ ba.",
        "answer": "Dữ liệu mã hóa AES-256 khi lưu trữ, TLS 1.3 khi truyền, tuân thủ GDPR.",
    },
    {
        "id": "DOC-009",
        "title": "Xuất dữ liệu",
        "keywords": ["xuất", "export", "dữ liệu", "csv", "json", "tải về", "backup"],
        "text": "Có thể xuất dữ liệu định dạng CSV hoặc JSON tại Cài đặt > Dữ liệu > Xuất. "
                "File xuất được gửi qua email trong vòng 24 giờ.",
        "answer": "Xuất dữ liệu CSV/JSON tại Cài đặt > Dữ liệu > Xuất; file gửi qua email trong 24h.",
    },
    {
        "id": "DOC-010",
        "title": "Cài đặt thông báo",
        "keywords": ["thông báo", "notification", "email", "push", "tắt", "cài đặt"],
        "text": "Tùy chỉnh thông báo tại Cài đặt > Thông báo. Có thể bật/tắt riêng email, "
                "push và thông báo trong ứng dụng cho từng loại sự kiện.",
        "answer": "Tùy chỉnh email/push/in-app riêng tại Cài đặt > Thông báo.",
    },
    {
        "id": "DOC-011",
        "title": "Sự cố đăng nhập",
        "keywords": ["đăng nhập", "login", "lỗi", "khóa", "tài khoản bị khóa", "sai mật khẩu"],
        "text": "Sau 5 lần nhập sai mật khẩu, tài khoản bị khóa tạm thời 15 phút. "
                "Nếu vẫn không đăng nhập được, hãy đặt lại mật khẩu hoặc liên hệ hỗ trợ.",
        "answer": "Sai mật khẩu 5 lần sẽ khóa 15 phút; sau đó đặt lại mật khẩu hoặc liên hệ hỗ trợ.",
    },
    {
        "id": "DOC-012",
        "title": "Liên hệ hỗ trợ",
        "keywords": ["liên hệ", "hỗ trợ", "support", "email", "hotline", "phản hồi"],
        "text": "Liên hệ hỗ trợ qua email support@example.com (phản hồi trong 24h) hoặc "
                "hotline 1900-1234 (8h-22h hàng ngày). Gói Enterprise có hỗ trợ 24/7.",
        "answer": "Hỗ trợ qua support@example.com (24h) hoặc hotline 1900-1234 (8h-22h).",
    },
    {
        "id": "DOC-013",
        "title": "Chia sẻ & Phân quyền",
        "keywords": ["chia sẻ", "share", "phân quyền", "thành viên", "vai trò", "admin", "viewer"],
        "text": "Mời thành viên tại Cài đặt > Nhóm. Có 3 vai trò: Admin (toàn quyền), "
                "Editor (chỉnh sửa), Viewer (chỉ xem). Chỉ Admin mới mời được thành viên.",
        "answer": "Ba vai trò: Admin, Editor, Viewer; chỉ Admin mới mời được thành viên mới.",
    },
    {
        "id": "DOC-014",
        "title": "Tích hợp ứng dụng bên thứ ba",
        "keywords": ["tích hợp", "integration", "webhook", "slack", "zapier", "kết nối"],
        "text": "Hỗ trợ tích hợp sẵn với Slack, Zapier và Google Drive. Ngoài ra có thể "
                "dùng Webhook tùy chỉnh tại Cài đặt > Tích hợp để nhận sự kiện realtime.",
        "answer": "Tích hợp sẵn Slack, Zapier, Google Drive và Webhook tùy chỉnh.",
    },
    {
        "id": "DOC-015",
        "title": "Khôi phục dữ liệu đã xóa",
        "keywords": ["khôi phục", "restore", "thùng rác", "trash", "xóa nhầm", "30 ngày"],
        "text": "Mục đã xóa được giữ trong Thùng rác 30 ngày và có thể khôi phục tại "
                "Cài đặt > Thùng rác. Sau 30 ngày, dữ liệu bị xóa vĩnh viễn.",
        "answer": "Mục đã xóa nằm trong Thùng rác 30 ngày, khôi phục tại Cài đặt > Thùng rác.",
    },
]

# Index nhanh theo id
DOC_BY_ID: Dict[str, Dict] = {d["id"]: d for d in DOCUMENTS}
ALL_IDS: List[str] = [d["id"] for d in DOCUMENTS]


def get_document(doc_id: str) -> Dict:
    return DOC_BY_ID[doc_id]
