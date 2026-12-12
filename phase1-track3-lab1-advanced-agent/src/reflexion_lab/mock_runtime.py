from __future__ import annotations
import os
import time
import json
from dotenv import load_dotenv
from .schemas import QAExample, JudgeResult, ReflectionEntry
from .utils import normalize_answer

# Load environmental variables from .env file
load_dotenv()

# Global mode switcher ("mock" or "real")
RUNTIME_MODE = "mock"

# Global metrics tracker
_metrics = {"tokens": 0, "latency_ms": 0}

def get_and_reset_metrics() -> tuple[int, int]:
    global _metrics
    tokens = _metrics["tokens"]
    latency = _metrics["latency_ms"]
    _metrics["tokens"] = 0
    _metrics["latency_ms"] = 0
    return tokens, latency

# Initialize clients
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

client = None
if GEMINI_API_KEY:
    try:
        from google import genai
        client = genai.Client(api_key=GEMINI_API_KEY)
    except Exception as e:
        print(f"Error initializing google-genai client: {e}")

openai_client = None
if OPENAI_API_KEY:
    try:
        import openai
        openai_client = openai.OpenAI(api_key=OPENAI_API_KEY)
    except Exception as e:
        print(f"Error initializing openai client: {e}")

_last_request_time = 0.0

def llm_generate(prompt: str, system_instruction: str = None, response_schema = None) -> str:
    global _last_request_time
    
    # Strictly respect 15 RPM limits by ensuring at least 4.2s delay between consecutive calls
    elapsed = time.time() - _last_request_time
    if elapsed < 4.2:
        sleep_time = 4.2 - elapsed
        time.sleep(sleep_time)
        
    start_time = time.time()
    content = ""
    tokens = 0
    
    max_retries = 5
    base_delay = 5.0
    
    if client:
        # Using google-genai SDK
        model_name = os.getenv("GEMINI_MODEL_NAME", "gemini-2.5-flash")
        for attempt in range(max_retries):
            try:
                from google.genai import types
                config_args = {}
                if system_instruction:
                    config_args["system_instruction"] = system_instruction
                if response_schema:
                    config_args["response_mime_type"] = "application/json"
                    config_args["response_schema"] = response_schema
                
                config = types.GenerateContentConfig(**config_args) if config_args else None
                
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config
                )
                content = response.text
                if response.usage_metadata:
                    tokens = response.usage_metadata.total_token_count
                break  # success, break loop
            except Exception as e:
                err_msg = str(e)
                is_retryable = "429" in err_msg or "503" in err_msg or "RESOURCE_EXHAUSTED" in err_msg or "UNAVAILABLE" in err_msg or "rate" in err_msg.lower() or "quota" in err_msg.lower() or "overloaded" in err_msg.lower() or "unavailable" in err_msg.lower()
                if is_retryable and attempt < max_retries - 1:
                    sleep_time = base_delay * (2 ** attempt)
                    print(f"Gemini API rate/availability limit hit ({model_name}). Retrying in {sleep_time:.2f}s... (Attempt {attempt + 1}/{max_retries})")
                    time.sleep(sleep_time)
                else:
                    print(f"Gemini API error (model: {model_name}): {e}. Falling back to OpenAI if configured.")
                    if openai_client:
                        return _openai_fallback(prompt, system_instruction, response_schema, start_time)
                    raise e
    elif openai_client:
        return _openai_fallback(prompt, system_instruction, response_schema, start_time)
    else:
        # Fallback if no keys available but runtime was set to real
        raise ValueError("No API keys (GEMINI_API_KEY or OPENAI_API_KEY) configured or clients initialized.")
        
    latency = int((time.time() - start_time) * 1000)
    
    global _metrics
    _metrics["tokens"] += tokens if tokens > 0 else 0
    _metrics["latency_ms"] += latency
    
    _last_request_time = time.time()
    return content

def _openai_fallback(prompt: str, system_instruction: str = None, response_schema = None, start_time: float = None) -> str:
    global _last_request_time
    
    # Strictly respect 15 RPM limits for OpenAI fallback
    elapsed = time.time() - _last_request_time
    if elapsed < 4.2:
        sleep_time = 4.2 - elapsed
        time.sleep(sleep_time)
        
    if start_time is None:
        start_time = time.time()
    model_name = os.getenv("OPENAI_MODEL_NAME", "gpt-4o-mini")
    max_retries = 5
    base_delay = 5.0
    for attempt in range(max_retries):
        try:
            messages = []
            if system_instruction:
                messages.append({"role": "system", "content": system_instruction})
            messages.append({"role": "user", "content": prompt})
            
            kwargs = {}
            if response_schema:
                kwargs["response_format"] = response_schema
            
            response = openai_client.beta.chat.completions.parse(
                model=model_name,
                messages=messages,
                **kwargs
            )
            content = response.choices[0].message.content
            tokens = response.usage.total_tokens if response.usage else 0
            latency = int((time.time() - start_time) * 1000)
            
            global _metrics
            _metrics["tokens"] += tokens
            _metrics["latency_ms"] += latency
            
            _last_request_time = time.time()
            return content
        except Exception as e:
            is_retryable = "429" in err_msg or "503" in err_msg or "rate" in err_msg.lower() or "quota" in err_msg.lower() or "unavailable" in err_msg.lower()
            if is_retryable and attempt < max_retries - 1:
                sleep_time = base_delay * (2 ** attempt)
                print(f"OpenAI API rate/availability limit hit ({model_name}). Retrying in {sleep_time:.2f}s... (Attempt {attempt + 1}/{max_retries})")
                time.sleep(sleep_time)
            else:
                raise e


# Original mock data structures for deterministic mock runs
FIRST_ATTEMPT_WRONG = {"hp2": "London", "hp4": "Atlantic Ocean", "hp6": "Red Sea", "hp8": "Andes"}
FAILURE_MODE_BY_QID = {"hp2": "incomplete_multi_hop", "hp4": "wrong_final_answer", "hp6": "entity_drift", "hp8": "entity_drift"}

def actor_answer(example: QAExample, attempt_id: int, agent_type: str, reflection_memory: list[str]) -> str:
    if RUNTIME_MODE == "mock":
        if example.qid not in FIRST_ATTEMPT_WRONG:
            return example.gold_answer
        if agent_type == "react":
            return FIRST_ATTEMPT_WRONG[example.qid]
        if attempt_id == 1 and not reflection_memory:
            return FIRST_ATTEMPT_WRONG[example.qid]
        return example.gold_answer

    # Real LLM logic
    context_str = "\n\n".join([f"Document Title: {chunk.title}\nDocument Text: {chunk.text}" for chunk in example.context])
    prompt = f"Question: {example.question}\n\nContext:\n{context_str}\n"
    if reflection_memory:
        prompt += "\nReflection Memory (strategies from previous failures):\n"
        for i, ref in enumerate(reflection_memory):
            prompt += f"- Strategy {i+1}: {ref}\n"
    prompt += "\nProvide a brief, direct, and factual answer to the question using only the context above."
    
    from .prompts import ACTOR_SYSTEM
    ans = llm_generate(prompt, system_instruction=ACTOR_SYSTEM)
    return ans.strip()

def evaluator(example: QAExample, answer: str) -> JudgeResult:
    if RUNTIME_MODE == "mock":
        if normalize_answer(example.gold_answer) == normalize_answer(answer):
            return JudgeResult(score=1, reason="Final answer matches the gold answer after normalization.")
        if normalize_answer(answer) == "london":
            return JudgeResult(score=0, reason="The answer stopped at the birthplace city and never completed the second hop to the river.", missing_evidence=["Need to identify the river that flows through London."], spurious_claims=[])
        return JudgeResult(score=0, reason="The final answer selected the wrong second-hop entity.", missing_evidence=["Need to ground the answer in the second paragraph."], spurious_claims=[answer])

    # Real LLM evaluator
    prompt = f"Question: {example.question}\nGround Truth Answer (Gold): {example.gold_answer}\nPredicted Answer: {answer}"
    from .prompts import EVALUATOR_SYSTEM
    try:
        response_text = llm_generate(prompt, system_instruction=EVALUATOR_SYSTEM, response_schema=JudgeResult)
        data = json.loads(response_text)
        return JudgeResult(**data)
    except Exception as e:
        print(f"Error during evaluator parsing: {e}. Falling back to default JudgeResult.")
        score = 1 if normalize_answer(example.gold_answer) == normalize_answer(answer) else 0
        return JudgeResult(
            score=score,
            reason=f"Fallback assessment. Evaluator API error: {e}",
            missing_evidence=[] if score == 1 else ["Unable to determine missing evidence due to API error"],
            spurious_claims=[]
        )

def reflector(example: QAExample, attempt_id: int, judge: JudgeResult) -> ReflectionEntry:
    if RUNTIME_MODE == "mock":
        strategy = "Do the second hop explicitly: birthplace city -> river through that city." if example.qid == "hp2" else "Verify the final entity against the second paragraph before answering."
        return ReflectionEntry(attempt_id=attempt_id, failure_reason=judge.reason, lesson="A partial first-hop answer is not enough; the final answer must complete all hops.", next_strategy=strategy)

    # Real LLM reflection
    context_str = "\n\n".join([f"Document Title: {chunk.title}\nDocument Text: {chunk.text}" for chunk in example.context])
    prompt = f"Question: {example.question}\nContext:\n{context_str}\n\nFailed Answer: (not matching gold)\nEvaluator explanation: {judge.reason}\nMissing Evidence: {judge.missing_evidence}\nSpurious Claims: {judge.spurious_claims}\n\nPlease analyze this failure and generate reflection strategy for attempt {attempt_id}."
    from .prompts import REFLECTOR_SYSTEM
    try:
        response_text = llm_generate(prompt, system_instruction=REFLECTOR_SYSTEM, response_schema=ReflectionEntry)
        data = json.loads(response_text)
        data["attempt_id"] = attempt_id
        return ReflectionEntry(**data)
    except Exception as e:
        print(f"Error during reflector parsing: {e}. Falling back to default ReflectionEntry.")
        return ReflectionEntry(
            attempt_id=attempt_id,
            failure_reason=judge.reason,
            lesson="Failed to generate lesson learned due to API error.",
            next_strategy="Analyze multi-hop connections between context paragraphs more carefully."
        )
