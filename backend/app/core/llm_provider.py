import os
import json
import re
from typing import Dict, Any, List, Optional
from app.core.config import settings

_groq_client = None
_gemini_client = None

def get_groq_client(timeout: float = 12.0):
    """Tái sử dụng singleton Groq client với HTTP Keep-Alive"""
    global _groq_client
    groq_key = getattr(settings, "GROQ_API_KEY", "") or os.getenv("GROQ_API_KEY", "")
    if _groq_client is None and groq_key and groq_key.strip():
        try:
            import openai
            _groq_client = openai.OpenAI(
                base_url="https://api.groq.com/openai/v1",
                api_key=groq_key.strip(),
                timeout=timeout
            )
        except Exception as e:
            print(f"[Warning] Failed to initialize Groq client: {e}")
    return _groq_client

def get_gemini_client():
    """Tái sử dụng singleton Gemini client"""
    global _gemini_client
    gemini_key = getattr(settings, "GEMINI_API_KEY", "") or os.getenv("GEMINI_API_KEY", "")
    if _gemini_client is None and gemini_key and gemini_key.strip():
        try:
            from google import genai
            _gemini_client = genai.Client(api_key=gemini_key.strip())
        except Exception as e:
            print(f"[Warning] Failed to initialize Gemini client: {e}")
    return _gemini_client

def extract_json_from_text(raw_text: str) -> Optional[Dict[str, Any]]:
    """Trích xuất và parse JSON an toàn từ phản hồi text của LLM"""
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    # Loại bỏ code block markdown nếu có: ```json ... ```
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        cleaned = cleaned.strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Thử regex tìm object JSON từ ngoặc nhọn đầu tiên đến ngoặc cuối cùng
        match = re.search(r"(\{.*\})", cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
    return None

def call_llm_json(
    prompt: str,
    system_instruction: Optional[str] = None,
    preferred_groq_models: Optional[List[str]] = None,
    timeout: float = 12.0
) -> Optional[Dict[str, Any]]:
    """
    Gọi LLM đa tầng (Multi-Provider Fallback Cascade):
    1. Tuyến 1: Groq AI siêu tốc (~300 tokens/s) với luân phiên model: llama-3.3-70b -> qwen -> llama-3.1-8b
    2. Tuyến 2: Google Gemini (gemini-3.5-flash-lite, gemini-3.6-flash, gemini-3.8-flash)
    3. Tuyến 3: OpenAI (gpt-4o-mini nếu cấu hình)
    """
    sys_prompt = system_instruction or "You are an English education expert. Return strictly valid JSON."

    # 1. TUYẾN 1: Groq AI (Ưu tiên số 1 - Chống nghẽn 15 RPM)
    groq_client = get_groq_client(timeout=timeout)
    if groq_client:
        models = preferred_groq_models or [
            "qwen/qwen3.8-27b",
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b"
        ]
        for g_model in models:
            try:
                messages = [
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": prompt}
                ]
                res = groq_client.chat.completions.create(
                    model=g_model,
                    messages=messages,
                    response_format={"type": "json_object"},
                    temperature=0.2,
                    timeout=timeout
                )
                raw_content = res.choices[0].message.content
                parsed = extract_json_from_text(raw_content)
                if parsed is not None:
                    return parsed
            except Exception as g_err:
                print(f"[Warning] Groq model {g_model} failed or rate-limited: {g_err}")
                continue

    # 2. TUYẾN 2: Google Gemini AI (Dự phòng chiến lược khi Groq hết hạn ngạch hoặc lỗi)
    gemini_client = get_gemini_client()
    if gemini_client:
        gemini_models = ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"]
        full_content = f"{sys_prompt}\n\nTask:\n{prompt}"
        for gem_model in gemini_models:
            try:
                res = gemini_client.models.generate_content(
                    model=gem_model,
                    contents=full_content,
                    config={"response_mime_type": "application/json"}
                )
                if res and res.text:
                    parsed = extract_json_from_text(res.text)
                    if parsed is not None:
                        return parsed
            except Exception as gem_err:
                print(f"[Warning] Gemini model {gem_model} failed or timed out: {gem_err}")
                continue

    # 3. TUYẾN 3: OpenAI API (Nếu cấu hình OPENAI_API_KEY)
    openai_key = getattr(settings, "OPENAI_API_KEY", "") or os.getenv("OPENAI_API_KEY", "")
    if openai_key and openai_key.strip():
        try:
            import openai
            o_client = openai.OpenAI(api_key=openai_key.strip(), timeout=timeout)
            res = o_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.3
            )
            raw_content = res.choices[0].message.content
            parsed = extract_json_from_text(raw_content)
            if parsed is not None:
                return parsed
        except Exception as o_err:
            print(f"[Warning] OpenAI fallback failed: {o_err}")

    return None
