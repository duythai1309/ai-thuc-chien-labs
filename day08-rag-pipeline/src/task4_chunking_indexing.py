"""
Task 4 — Chunking & Indexing vào Vector Store.

Hướng dẫn:
    1. Đọc toàn bộ markdown files từ data/standardized/
    2. Chọn 1 chunking strategy (giải thích lý do)
    3. Chọn 1 embedding model (giải thích lý do)
    4. Index vào vector store (sử dụng local file-based pickle làm vector store)
"""

import pickle
from pathlib import Path
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer

STANDARDIZED_DIR = Path(__file__).parent.parent / "data" / "standardized"
VECTOR_STORE_PATH = Path(__file__).parent.parent / "data" / "vector_store.pkl"


# =============================================================================
# CONFIGURATION — Giải thích lựa chọn của bạn trong comment
# =============================================================================

# CHUNK_SIZE = 500: Chọn 500 ký tự vì độ dài này đủ chứa một câu đầy đủ/đoạn ngắn 
# của điều luật mà không làm loãng thông tin ngữ nghĩa khi sinh embedding.
CHUNK_SIZE = 500        

# CHUNK_OVERLAP = 50: Chọn overlap 50 ký tự để bảo toàn mối liên hệ ngữ nghĩa
# giữa các chunk liền kề, tránh mất thông tin ở ranh giới cắt.
CHUNK_OVERLAP = 50      

# Sử dụng RecursiveCharacterTextSplitter để ưu tiên cắt theo các ranh giới tự nhiên
# như xuống dòng kép, xuống dòng đơn, rồi mới tới dấu câu và khoảng trắng.
CHUNKING_METHOD = "recursive"

# Chọn BAAI/bge-m3 vì đây là mô hình đa ngôn ngữ hàng đầu hiện nay, 
# đặc biệt hỗ trợ tiếng Việt cực tốt, cho độ chính xác cao trong bài toán RAG pháp luật.
EMBEDDING_MODEL = "BAAI/bge-m3"  
EMBEDDING_DIM = 1024

VECTOR_STORE = "local_pickle"  # Đã đổi từ weaviate sang local pickle do không có Docker/Weaviate


# =============================================================================
# IMPLEMENTATION
# =============================================================================

def load_documents() -> list[dict]:
    """
    Đọc toàn bộ markdown files từ data/standardized/.

    Returns:
        List of {'content': str, 'metadata': {'source': str, 'type': str}}
    """
    documents = []
    if not STANDARDIZED_DIR.exists():
        print(f"⚠ Thư mục {STANDARDIZED_DIR} không tồn tại!")
        return documents

    for md_file in STANDARDIZED_DIR.rglob("*.md"):
        content = md_file.read_text(encoding="utf-8")
        doc_type = "legal" if "legal" in str(md_file.parent) else "news"
        documents.append({
            "content": content,
            "metadata": {"source": md_file.name, "type": doc_type}
        })
    return documents


def chunk_documents(documents: list[dict]) -> list[dict]:
    """
    Chunk documents theo strategy đã chọn.

    Returns:
        List of {'content': str, 'metadata': dict} — mỗi item là 1 chunk
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""]
    )
    
    chunks = []
    for doc in documents:
        splits = splitter.split_text(doc["content"])
        for i, chunk_text in enumerate(splits):
            if chunk_text.strip():
                chunks.append({
                    "content": chunk_text.strip(),
                    "metadata": {
                        **doc["metadata"],
                        "chunk_index": i
                    }
                })
    return chunks


def embed_chunks(chunks: list[dict]) -> list[dict]:
    """
    Embed toàn bộ chunks bằng model đã chọn.

    Returns:
        Mỗi chunk dict được thêm key 'embedding': list[float]
    """
    print(f"Đang load mô hình embedding: {EMBEDDING_MODEL}...")
    model = SentenceTransformer(EMBEDDING_MODEL)
    texts = [c["content"] for c in chunks]
    print(f"Đang sinh embedding cho {len(chunks)} chunks...")
    embeddings = model.encode(texts, show_progress_bar=True)
    
    for chunk, emb in zip(chunks, embeddings):
        chunk["embedding"] = emb.tolist()
    return chunks


def index_to_vectorstore(chunks: list[dict]):
    """
    Lưu chunks vào local pickle vector store.
    """
    VECTOR_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(VECTOR_STORE_PATH, "wb") as f:
        pickle.dump(chunks, f)
    print(f"✓ Đã lưu thành công {len(chunks)} chunks vào: {VECTOR_STORE_PATH}")


def run_pipeline():
    """Chạy toàn bộ pipeline: load → chunk → embed → index."""
    print("=" * 50)
    print("Task 4: Chunking & Indexing")
    print(f"  Chunking: {CHUNKING_METHOD} (size={CHUNK_SIZE}, overlap={CHUNK_OVERLAP})")
    print(f"  Embedding: {EMBEDDING_MODEL} (dim={EMBEDDING_DIM})")
    print(f"  Vector Store: {VECTOR_STORE}")
    print("=" * 50)

    docs = load_documents()
    print(f"\n✓ Loaded {len(docs)} documents")

    chunks = chunk_documents(docs)
    print(f"✓ Created {len(chunks)} chunks")

    chunks = embed_chunks(chunks)
    print(f"✓ Embedded {len(chunks)} chunks")

    index_to_vectorstore(chunks)
    print("✓ Indexed to vector store")


if __name__ == "__main__":
    run_pipeline()
