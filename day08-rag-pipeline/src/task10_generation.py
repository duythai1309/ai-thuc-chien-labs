"""
Task 10 — Generation Có Citation.

Hướng dẫn:
    1. Chọn top_k, top_p phù hợp (giải thích lý do)
    2. Sắp xếp lại chunks sau reranking để tránh "lost in the middle"
    3. Inject context vào prompt
    4. Yêu cầu LLM trả lời có citation
    5. Nếu không đủ evidence → "I cannot verify this information"
"""

import os
from dotenv import load_dotenv

load_dotenv()

try:
    from .task9_retrieval_pipeline import retrieve
except ImportError:
    from task9_retrieval_pipeline import retrieve


# =============================================================================
# CONFIGURATION — Giải thích lựa chọn
# =============================================================================

# top_k: Số chunks đưa vào context
# Chọn 5 vì: đủ evidence mà không quá dài gây lost in the middle
TOP_K = 5

# top_p (nucleus sampling): Xác suất tích luỹ cho token generation
# Chọn 0.9 vì: đủ diverse nhưng không quá random
TOP_P = 0.9

# temperature: Độ ngẫu nhiên của output
# Chọn 0.3 vì: RAG cần factual, ít sáng tạo
TEMPERATURE = 0.3


# =============================================================================
# SYSTEM PROMPT
# =============================================================================

SYSTEM_PROMPT = """Answer the following question comprehensively in Vietnamese.
For every statement of fact or claim, immediately insert a citation in brackets
linking to the specific source (e.g., [Luật Phòng chống ma tuý 2021, Điều 3]
or [VnExpress, 2024]).

If the information is not explicitly stated in the provided context or knowledge
base, state 'Tôi không thể xác minh thông tin này từ nguồn hiện có' rather than
guessing.

Rules:
- Only use information from the provided context
- Every factual claim MUST have a citation
- If context is insufficient, say so clearly
- Structure your answer with clear paragraphs"""


# =============================================================================
# DOCUMENT REORDERING (tránh lost in the middle)
# =============================================================================

def reorder_for_llm(chunks: list[dict]) -> list[dict]:
    """
    Sắp xếp chunks để tránh "lost in the middle" effect.

    LLM nhớ tốt thông tin ở ĐẦU và CUỐI prompt, quên thông tin ở GIỮA.
    Strategy: đặt chunks quan trọng nhất ở đầu và cuối, kém quan trọng ở giữa.

    Input order (by score):  [1, 2, 3, 4, 5]
    Output order:            [1, 3, 5, 4, 2]
    (best first, worst in middle, second-best last)
    """
    if len(chunks) <= 2:
        return chunks

    reordered = []
    # Nhóm thứ nhất: các index chẵn (0, 2, 4...) -> đưa vào đầu
    for i in range(0, len(chunks), 2):
        reordered.append(chunks[i])
        
    # Nhóm thứ hai: các index lẻ (1, 3...) nhưng đảo ngược -> đưa vào cuối
    start = len(chunks) - 1
    if start % 2 == 0:
        start -= 1
    for i in range(start, 0, -2):
        reordered.append(chunks[i])
        
    return reordered


# =============================================================================
# CONTEXT FORMATTING
# =============================================================================

def format_context(chunks: list[dict]) -> str:
    """
    Format chunks thành context string cho prompt.
    Mỗi chunk có label source để LLM có thể cite.
    """
    context_parts = []
    for i, chunk in enumerate(chunks, 1):
        source = chunk.get("metadata", {}).get("source", f"Source {i}")
        doc_type = chunk.get("metadata", {}).get("type", "unknown")
        context_parts.append(
            f"[Document {i} | Source: {source} | Type: {doc_type}]\n"
            f"{chunk['content']}\n"
        )
    return "\n---\n".join(context_parts)


# =============================================================================
# GENERATION
# =============================================================================

def generate_with_citation(query: str, top_k: int = TOP_K) -> dict:
    """
    End-to-end RAG generation có citation.
    Hỗ trợ cả OpenAI API và Gemini API với cơ chế tự động thử nhiều mô hình (fallback chain).
    """
    openai_api_key = os.getenv("OPENAI_API_KEY", "")
    gemini_api_key = os.getenv("GEMINI_API_KEY", "")

    has_openai = openai_api_key and not openai_api_key.startswith("sk-xxx") and openai_api_key != "sk-xxx"
    has_gemini = gemini_api_key and not gemini_api_key.startswith("gemini_") and gemini_api_key != "xxx"

    if not has_openai and not has_gemini:
        raise ValueError("Vui lòng cấu hình OPENAI_API_KEY hoặc GEMINI_API_KEY trong file .env")

    # Step 1: Retrieve
    chunks = retrieve(query, top_k=top_k)

    # Step 2: Reorder
    reordered = reorder_for_llm(chunks)

    # Step 3: Format context
    context = format_context(reordered)

    # Step 4: Build prompt
    user_message = f"""Context:\n{context}\n\n---\n\nQuestion: {query}"""

    # Step 5: Call LLM
    if has_gemini:
        print("Calling Gemini API...")
        import google.generativeai as genai
        genai.configure(api_key=gemini_api_key)
        
        # Danh sách mô hình thử nghiệm tuần tự đề phòng cạn hạn ngạch (quota)
        gemini_models = [
            "gemini-2.0-flash", 
            "gemini-2.0-flash-lite", 
            "gemini-flash-latest", 
            "gemini-flash-lite-latest",
            "gemini-1.5-flash",
            "gemini-pro-latest"
        ]
        
        answer = None
        last_err = None
        
        for model_name in gemini_models:
            print(f"Trying Gemini model: {model_name}...")
            try:
                model = genai.GenerativeModel(
                    model_name=model_name,
                    generation_config={
                        "temperature": TEMPERATURE,
                        "top_p": TOP_P,
                    },
                    system_instruction=SYSTEM_PROMPT
                )
                response = model.generate_content(user_message)
                answer = response.text
                print(f"  ✓ Success using {model_name}")
                break
            except Exception as e:
                print(f"  ✗ Failed for {model_name}: {e}")
                last_err = e
                
        if answer is None:
            raise last_err
    else:
        print("Calling OpenAI API...")
        from openai import OpenAI
        client = OpenAI(api_key=openai_api_key)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message}
            ],
            temperature=TEMPERATURE,
            top_p=TOP_P,
        )
        answer = response.choices[0].message.content

    # Step 6: Return
    return {
        "answer": answer,
        "sources": chunks,
        "retrieval_source": chunks[0].get("source", "hybrid") if chunks else "none"
    }


def rewrite_query(
    query: str,
    history: list[dict],
    provider: str = "Gemini",
    model_name: str = None,
) -> str:
    """
    Sử dụng LLM để viết lại câu hỏi follow-up thành câu truy vấn độc lập (standalone query)
    dựa trên lịch sử trò chuyện.
    """
    if not history:
        return query

    # Format history for prompt
    history_str = ""
    for msg in history:
        role = "User" if msg["role"] == "user" else "Assistant"
        history_str += f"{role}: {msg['content']}\n"

    prompt = f"""Dưới đây là lịch sử cuộc trò chuyện và một câu hỏi tiếp theo của người dùng.
Nhiệm vụ của bạn là phân tích ngữ cảnh cuộc trò chuyện và viết lại câu hỏi tiếp theo thành một câu hỏi ĐỘC LẬP, đầy đủ ý nghĩa bằng Tiếng Việt để dùng cho công cụ tìm kiếm tài liệu (RAG).
YÊU CẦU:
- KHÔNG tự trả lời câu hỏi.
- KHÔNG thêm bất kỳ giải thích nào. Chỉ trả về duy nhất câu hỏi độc lập đã được viết lại.
- Giữ nguyên đại từ và danh từ liên quan (ví dụ: "tội này" -> thay bằng tên tội cụ thể đã nói ở trước).

Lịch sử trò chuyện:
{history_str}

Câu hỏi tiếp theo: {query}
Câu hỏi độc lập:"""

    openai_api_key = os.getenv("OPENAI_API_KEY", "")
    gemini_api_key = os.getenv("GEMINI_API_KEY", "")

    # Default model names if not provided
    if provider.lower() == "gemini":
        if not model_name:
            model_name = "gemini-2.0-flash"
        if not gemini_api_key or gemini_api_key.startswith("gemini_") or gemini_api_key == "xxx":
            raise ValueError("Chưa cấu hình GEMINI_API_KEY trong file .env")
        
        import google.generativeai as genai
        genai.configure(api_key=gemini_api_key)
        model = genai.GenerativeModel(
            model_name=model_name,
            generation_config={"temperature": 0.1}
        )
        response = model.generate_content(prompt)
        standalone = response.text.strip()
        # Clean up any potential markdown or quotes
        if standalone.startswith('"') and standalone.endswith('"'):
            standalone = standalone[1:-1]
        return standalone
    else:
        if not model_name:
            model_name = "gpt-4o-mini"
        if not openai_api_key or openai_api_key.startswith("sk-xxx") or openai_api_key == "sk-xxx":
            raise ValueError("Chưa cấu hình OPENAI_API_KEY trong file .env")
            
        from openai import OpenAI
        client = OpenAI(api_key=openai_api_key)
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "You are a helpful assistant that reformulates follow-up user questions into standalone search queries."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1
        )
        standalone = response.choices[0].message.content.strip()
        if standalone.startswith('"') and standalone.endswith('"'):
            standalone = standalone[1:-1]
        return standalone


def generate_with_citation_and_history(
    query: str,
    history: list[dict],
    chunks: list[dict],
    provider: str = "Gemini",
    model_name: str = None,
    temperature: float = TEMPERATURE,
    top_p: float = TOP_P,
) -> dict:
    """
    Generate câu trả lời có citation từ context và chat history.
    """
    openai_api_key = os.getenv("OPENAI_API_KEY", "")
    gemini_api_key = os.getenv("GEMINI_API_KEY", "")

    # Reorder chunks to prevent lost in the middle
    reordered = reorder_for_llm(chunks)
    context = format_context(reordered)

    # Format history
    history_str = ""
    # Format history up to the second to last message (exclude current prompt if it is already there)
    for msg in history:
        role = "User" if msg["role"] == "user" else "Assistant"
        history_str += f"{role}: {msg['content']}\n"

    user_message = f"Context:\n{context}\n\n---\n\n"
    if history_str:
        user_message += f"Conversation History:\n{history_str}\n\n---\n\n"
    user_message += f"Question: {query}"

    if provider.lower() == "gemini":
        if not model_name:
            model_name = "gemini-2.0-flash"
        if not gemini_api_key or gemini_api_key.startswith("gemini_") or gemini_api_key == "xxx":
            raise ValueError("Chưa cấu hình GEMINI_API_KEY trong file .env")
        
        import google.generativeai as genai
        genai.configure(api_key=gemini_api_key)
        model = genai.GenerativeModel(
            model_name=model_name,
            generation_config={
                "temperature": temperature,
                "top_p": top_p,
            },
            system_instruction=SYSTEM_PROMPT
        )
        response = model.generate_content(user_message)
        answer = response.text
    else:
        if not model_name:
            model_name = "gpt-4o-mini"
        if not openai_api_key or openai_api_key.startswith("sk-xxx") or openai_api_key == "sk-xxx":
            raise ValueError("Chưa cấu hình OPENAI_API_KEY trong file .env")
        
        from openai import OpenAI
        client = OpenAI(api_key=openai_api_key)
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message}
            ],
            temperature=temperature,
            top_p=top_p,
        )
        answer = response.choices[0].message.content

    return {
        "answer": answer,
        "sources": chunks,
        "retrieval_source": chunks[0].get("source", "hybrid") if chunks else "none"
    }


if __name__ == "__main__":
    test_queries = [
        "Hình phạt cho tội tàng trữ trái phép chất ma tuý theo pháp luật Việt Nam?",
        "Những nghệ sĩ nào đã bị bắt vì liên quan tới ma tuý?",
        "Quy trình cai nghiện bắt buộc theo Luật Phòng chống ma tuý 2021?",
    ]

    for q in test_queries:
        print(f"\n{'='*70}")
        print(f"Q: {q}")
        print("=" * 70)
        try:
            result = generate_with_citation(q)
            print(f"\nA: {result['answer']}")
            print(f"\n[Sources: {len(result['sources'])} chunks | via {result['retrieval_source']}]")
        except Exception as e:
            print(f"\nError: {e}")
