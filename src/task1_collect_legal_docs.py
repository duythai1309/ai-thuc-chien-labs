"""
Task 1 — Thu thập văn bản pháp luật về ma tuý và các chất cấm.

Hướng dẫn:
    1. Tìm tối thiểu 3 văn bản pháp luật (PDF/DOCX) từ các nguồn chính thống.
    2. Tải về và lưu vào data/landing/legal/
    3. Đặt tên file rõ ràng, không dấu, có năm ban hành.
"""

from pathlib import Path
import requests

DATA_DIR = Path(__file__).parent.parent / "data" / "landing" / "legal"

# Direct verified download links
LEGAL_DOCS = {
    "luat-phong-chong-ma-tuy-2021.pdf": "https://daihoctantrao.edu.vn/media/files/2021/matuy.pdf",
    "nghi-dinh-105-2021.pdf": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2021/12/105.signed_02.pdf",
    "bo-luat-hinh-su-2015.pdf": "https://qui.edu.vn/uploads/news/2021_09/6bo-luat-hinh-su-nam-2015.pdf"
}

def setup_directory():
    """Tạo thư mục data/landing/legal/ nếu chưa có."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"✓ Thư mục đã sẵn sàng: {DATA_DIR}")

def download_legal_docs():
    """Tải các file PDF về DATA_DIR nếu chưa tồn tại."""
    setup_directory()
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    for filename, url in LEGAL_DOCS.items():
        filepath = DATA_DIR / filename
        if filepath.exists() and filepath.stat().st_size > 1024:
            print(f"✓ File đã tồn tại: {filename} ({filepath.stat().st_size} bytes)")
            continue
            
        print(f"Đang tải {filename} từ {url}...")
        try:
            r = requests.get(url, headers=headers, timeout=30, verify=False)
            if r.status_code == 200 and len(r.content) > 1024:
                filepath.write_bytes(r.content)
                print(f"  ✓ Đã tải thành công: {filename}")
            else:
                print(f"  ✗ Tải thất bại {filename}: Status code {r.status_code}")
        except Exception as e:
            print(f"  ✗ Lỗi khi tải {filename}: {e}")

if __name__ == "__main__":
    download_legal_docs()
