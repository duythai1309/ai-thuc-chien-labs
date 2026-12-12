import os
import streamlit as st
from dotenv import load_dotenv

# Import RAG pipeline components
try:
    from src.task9_retrieval_pipeline import retrieve
    from src.task10_generation import (
        rewrite_query,
        generate_with_citation_and_history,
        SYSTEM_PROMPT
    )
except ImportError:
    import sys
    from pathlib import Path
    root_dir = Path(__file__).parent
    sys.path.insert(0, str(root_dir))
    sys.path.insert(0, str(root_dir / "src"))
    from src.task9_retrieval_pipeline import retrieve
    from src.task10_generation import (
        rewrite_query,
        generate_with_citation_and_history,
        SYSTEM_PROMPT
    )

load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Hệ thống Trợ Lý Luật Ma Túy - RAG Pipeline",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Dark Mode & Premium Aesthetics CSS Styling
custom_css = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&display=swap');

/* Main font */
html, body, [class*="css"], .stMarkdown {
    font-family: 'Outfit', sans-serif;
}

/* Background gradient */
.stApp {
    background: radial-gradient(circle at 50% 50%, #0f172a 0%, #020617 100%);
    color: #e2e8f0;
}

/* Sidebar styled glassmorphic */
[data-testid="stSidebar"] {
    background-color: rgba(15, 23, 42, 0.6) !important;
    backdrop-filter: blur(15px);
    border-right: 1px solid rgba(255, 255, 255, 0.05);
}

/* Title Header Gradient */
.title-container {
    background: linear-gradient(135deg, rgba(30, 41, 59, 0.5) 0%, rgba(15, 23, 42, 0.8) 100%);
    border: 1px solid rgba(255, 255, 255, 0.05);
    border-radius: 20px;
    padding: 24px;
    margin-bottom: 30px;
    backdrop-filter: blur(10px);
    box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
    text-align: center;
}

.title-text {
    background: linear-gradient(90deg, #3b82f6 0%, #8b5cf6 50%, #ec4899 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-weight: 800;
    font-size: 2.5rem;
    margin: 0;
    letter-spacing: -1px;
}

.subtitle-text {
    color: #94a3b8;
    font-size: 1.05rem;
    margin-top: 8px;
    margin-bottom: 0;
}

/* Native chat message bubbles styling override */
[data-testid="stChatMessage"] {
    background-color: rgba(30, 41, 59, 0.4) !important;
    border: 1px solid rgba(255, 255, 255, 0.05) !important;
    border-radius: 16px !important;
    padding: 16px !important;
    margin-bottom: 16px !important;
    box-shadow: 0 4px 12px 0 rgba(0, 0, 0, 0.1) !important;
    backdrop-filter: blur(8px);
}

[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p {
    color: #f1f5f9 !important;
    font-size: 1.05rem;
    line-height: 1.6;
}

/* Source Reference Card Styling */
.source-card {
    background: rgba(15, 23, 42, 0.4);
    border: 1px solid rgba(255, 255, 255, 0.05);
    border-radius: 12px;
    padding: 14px;
    margin-top: 10px;
    margin-bottom: 10px;
}

.source-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
}

.source-title {
    font-weight: 600;
    color: #60a5fa;
    font-size: 0.95rem;
    display: flex;
    align-items: center;
    gap: 6px;
}

.source-badge {
    padding: 2px 8px;
    border-radius: 20px;
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
}

.badge-legal {
    background-color: rgba(59, 130, 246, 0.15);
    color: #60a5fa;
    border: 1px solid rgba(59, 130, 246, 0.3);
}

.badge-news {
    background-color: rgba(139, 92, 246, 0.15);
    color: #a78bfa;
    border: 1px solid rgba(139, 92, 246, 0.3);
}

.badge-pageindex {
    background-color: rgba(245, 158, 11, 0.15);
    color: #fbbf24;
    border: 1px solid rgba(245, 158, 11, 0.3);
}

.source-score {
    color: #34d399;
    font-weight: 600;
    font-size: 0.85rem;
    background-color: rgba(52, 211, 153, 0.1);
    padding: 2px 8px;
    border-radius: 6px;
}

.source-content {
    color: #cbd5e1;
    font-size: 0.9rem;
    line-height: 1.5;
    background-color: rgba(0, 0, 0, 0.2);
    padding: 8px 12px;
    border-radius: 6px;
    border-left: 3px solid #60a5fa;
}

/* Sidebar Custom Labels */
.sidebar-section {
    font-weight: 700;
    color: #f1f5f9;
    font-size: 1rem;
    margin-top: 20px;
    margin-bottom: 10px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
    padding-bottom: 5px;
}

/* Input boxes, selectboxes styled */
div[data-baseweb="select"] {
    background-color: rgba(30, 41, 59, 0.5) !important;
}

</style>
"""
st.markdown(custom_css, unsafe_allow_html=True)

# Main Title Header
st.markdown(
    """
    <div class="title-container">
        <h1 class="title-text">⚖️ Drug Law RAG Assistant</h1>
        <p class="subtitle-text">Hệ thống trợ lý ảo trả lời câu hỏi pháp luật ma tuý & tin tức liên quan với trích dẫn tài liệu.</p>
    </div>
    """,
    unsafe_allow_html=True
)

# --- SIDEBAR CONFIGURATION ---
st.sidebar.markdown('<div class="sidebar-section">🤖 CẤU HÌNH LLM & PIPELINE</div>', unsafe_allow_html=True)

provider = st.sidebar.selectbox(
    "Nhà cung cấp LLM",
    options=["Gemini", "OpenAI"],
    index=0
)

# Select models dynamically
if provider == "Gemini":
    model_name = st.sidebar.selectbox(
        "Mô hình",
        options=[
            "gemini-2.0-flash",
            "gemini-2.0-flash-lite",
            "gemini-1.5-flash",
            "gemini-pro-latest"
        ],
        index=0
    )
else:
    model_name = st.sidebar.selectbox(
        "Mô hình",
        options=[
            "gpt-4o-mini",
            "gpt-4o",
            "gpt-3.5-turbo"
        ],
        index=0
    )

temperature = st.sidebar.slider(
    "LLM Temperature",
    min_value=0.0,
    max_value=1.0,
    value=0.3,
    step=0.1,
    help="Độ ngẫu nhiên của câu trả lời. Giá trị thấp cho câu trả lời chính xác, thực tế hơn."
)

st.sidebar.markdown('<div class="sidebar-section">🔍 CẤU HÌNH TRUY XUẤT (RETRIEVAL)</div>', unsafe_allow_html=True)

top_k = st.sidebar.slider(
    "Số lượng tài liệu (Top K)",
    min_value=1,
    max_value=10,
    value=5,
    help="Số lượng chunks tối đa được đưa vào ngữ cảnh của LLM."
)

score_threshold = st.sidebar.slider(
    "Ngưỡng điểm (Score Threshold)",
    min_value=0.1,
    max_value=0.9,
    value=0.3,
    step=0.05,
    help="Nếu điểm của kết quả hybrid tốt nhất dưới ngưỡng này, hệ thống sẽ tự động kích hoạt PageIndex fallback."
)

use_reranking = st.sidebar.toggle(
    "Bật Reranking (Cross-Encoder)",
    value=True,
    help="Sắp xếp lại các tài liệu truy xuất được bằng mô hình Cross-Encoder để tối ưu độ chính xác."
)

st.sidebar.markdown('<div class="sidebar-section">🧹 THAO TÁC</div>', unsafe_allow_html=True)
if st.sidebar.button("🗑️ Xoá lịch sử hội thoại", use_container_width=True):
    st.session_state.messages = []
    st.session_state.history = []
    st.rerun()

# --- INITIALIZE SESSION STATE ---
if "messages" not in st.session_state:
    st.session_state.messages = []
if "history" not in st.session_state:
    st.session_state.history = []

# --- DISPLAY CHAT HISTORY ---
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        
        # If there are sources, render them beautifully as cited documents
        if message["role"] == "assistant" and "sources" in message and message["sources"]:
            with st.expander("🔍 Tài liệu nguồn được sử dụng để trích dẫn"):
                for idx, src in enumerate(message["sources"], 1):
                    source_name = src.get("metadata", {}).get("source", "Không rõ nguồn")
                    doc_type = src.get("metadata", {}).get("type", "unknown")
                    score = src.get("score", 0.0)
                    content = src.get("content", "")
                    
                    # Choose badge class based on source
                    badge_class = "badge-legal"
                    badge_label = "Luật pháp"
                    if src.get("source") == "pageindex":
                        badge_class = "badge-pageindex"
                        badge_label = "PageIndex Fallback"
                    elif doc_type == "news":
                        badge_class = "badge-news"
                        badge_label = "Tin tức"
                        
                    st.markdown(
                        f"""
                        <div class="source-card">
                            <div class="source-header">
                                <div class="source-title">
                                    📄 [{idx}] {source_name}
                                    <span class="source-badge {badge_class}">{badge_label}</span>
                                </div>
                                <span class="source-score">Độ tương đồng: {score:.3f}</span>
                            </div>
                            <div class="source-content">
                                {content}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )

# --- CHAT INPUT & EXECUTION ---
if prompt := st.chat_input("Hãy đặt câu hỏi về luật ma tuý hoặc tin tức..."):
    # Display user input immediately
    with st.chat_message("user"):
        st.markdown(prompt)
    
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    # Executing pipeline
    with st.chat_message("assistant"):
        status_placeholder = st.empty()
        
        # 1. Standalone Query Rewriting
        status_placeholder.markdown("🔄 *Đang phân tích ngữ cảnh và viết lại câu hỏi...*")
        
        try:
            standalone_query = rewrite_query(
                query=prompt,
                history=st.session_state.history,
                provider=provider,
                model_name=model_name
            )
            # Log the standalone query in console for debugging
            print(f"Original: {prompt}")
            print(f"Standalone: {standalone_query}")
        except Exception as e:
            st.error(f"Lỗi khi viết lại câu hỏi: {e}")
            standalone_query = prompt
            
        # 2. Document Retrieval
        status_placeholder.markdown(f"🔍 *Đang tìm kiếm tài liệu cho: `{standalone_query}`...*")
        
        try:
            # Run retrieve pipeline
            retrieved_chunks = retrieve(
                query=standalone_query,
                top_k=top_k,
                score_threshold=score_threshold,
                use_reranking=use_reranking
            )
        except Exception as e:
            st.error(f"Lỗi khi truy xuất tài liệu: {e}")
            retrieved_chunks = []
            
        # 3. LLM Generation
        status_placeholder.markdown("✍️ *Đang tổng hợp thông tin và sinh câu trả lời...*")
        
        try:
            # Generate answer using context and history
            result = generate_with_citation_and_history(
                query=prompt,
                history=st.session_state.history,
                chunks=retrieved_chunks,
                provider=provider,
                model_name=model_name,
                temperature=temperature,
                top_p=0.9
            )
            
            answer = result["answer"]
            sources = result["sources"]
            
            # Clear status and show final answer
            status_placeholder.empty()
            st.markdown(answer)
            
            # Show sources expander
            if sources:
                with st.expander("🔍 Tài liệu nguồn được sử dụng để trích dẫn"):
                    for idx, src in enumerate(sources, 1):
                        source_name = src.get("metadata", {}).get("source", "Không rõ nguồn")
                        doc_type = src.get("metadata", {}).get("type", "unknown")
                        score = src.get("score", 0.0)
                        content = src.get("content", "")
                        
                        badge_class = "badge-legal"
                        badge_label = "Luật pháp"
                        if src.get("source") == "pageindex":
                            badge_class = "badge-pageindex"
                            badge_label = "PageIndex Fallback"
                        elif doc_type == "news":
                            badge_class = "badge-news"
                            badge_label = "Tin tức"
                            
                        st.markdown(
                            f"""
                            <div class="source-card">
                                <div class="source-header">
                                    <div class="source-title">
                                        📄 [{idx}] {source_name}
                                        <span class="source-badge {badge_class}">{badge_label}</span>
                                    </div>
                                    <span class="source-score">Độ tương đồng: {score:.3f}</span>
                                </div>
                                <div class="source-content">
                                    {content}
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True
                        )
            
            # Save assistant message
            st.session_state.messages.append({
                "role": "assistant",
                "content": answer,
                "sources": sources
            })
            
            # Update history list (stored in simple form for rewrite API prompt)
            st.session_state.history.append({"role": "user", "content": prompt})
            st.session_state.history.append({"role": "assistant", "content": answer})
            
        except Exception as e:
            status_placeholder.empty()
            st.error(f"Lỗi khi xử lý trả lời: {e}")
            st.session_state.messages.append({
                "role": "assistant",
                "content": f"Đã xảy ra lỗi hệ thống: {e}",
                "sources": []
            })
