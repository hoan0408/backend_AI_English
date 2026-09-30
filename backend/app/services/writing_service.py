import re
import json
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.writing import WritingResult
from app.schemas.writing import WritingErrorDetail, WritingResultResponse

def evaluate_writing_with_rules(text: str) -> Dict[str, Any]:
    """
    Quy trình đánh giá và sửa lỗi ngữ pháp thông minh (Smart Heuristic Rule Engine)
    sử dụng khi chưa nạp API Key của OpenAI/Gemini hoặc khi mạng offline.
    """
    errors: List[Dict[str, str]] = []
    corrected = text
    
    # 1. Kiểm tra viết hoa đầu câu hoặc chữ 'i' đứng một mình
    if re.search(r'\b(i)\b', corrected):
        errors.append({
            "error_type": "Capitalization",
            "original_fragment": "i",
            "corrected_fragment": "I",
            "explanation": "Đại từ nhân xưng 'I' phải luôn luôn được viết hoa trong tiếng Anh."
        })
        corrected = re.sub(r'\b(i)\b', 'I', corrected)

    # 2. Quy tắc mạo từ 'a' trước nguyên âm
    a_an_pattern = re.compile(r'\b(a)\s+([aeiouAEIOU]\w+)\b')
    for match in a_an_pattern.finditer(corrected):
        orig = f"a {match.group(2)}"
        corr = f"an {match.group(2)}"
        errors.append({
            "error_type": "Grammar",
            "original_fragment": orig,
            "corrected_fragment": corr,
            "explanation": f"Sử dụng mạo từ 'an' trước các từ bắt đầu bằng nguyên âm phát âm: '{corr}'."
        })
    corrected = a_an_pattern.sub(r'an \2', corrected)

    # 3. Chủ ngữ số ít đi với động từ không chia (Subject-Verb Agreement)
    sva_rules = [
        (r'\b(he|she|it)\s+go\b', r'\1 goes', "Động từ 'go' cần chia ngôi thứ 3 số ít thành 'goes'."),
        (r'\b(he|she|it)\s+have\b', r'\1 has', "Động từ 'have' cần chia ngôi thứ 3 số ít thành 'has'."),
        (r'\b(he|she|it)\s+don\'?t\b', r"\1 doesn't", "Trợ động từ phủ định ngôi thứ 3 số ít là 'doesn't' thay vì 'don't'."),
        (r'\b(they|we|you)\s+is\b', r'\1 are', "Chủ ngữ số nhiều đi với to-be 'are'."),
        (r'\b(I)\s+is\b', r'\1 am', "Chủ ngữ 'I' đi với to-be 'am'."),
        (r'\b(I)\s+has\b', r'\1 have', "Chủ ngữ 'I' đi với động từ 'have'."),
    ]
    for pattern, replacement, explanation in sva_rules:
        match = re.search(pattern, corrected, re.IGNORECASE)
        if match:
            orig = match.group(0)
            corr = re.sub(pattern, replacement, orig, flags=re.IGNORECASE)
            errors.append({
                "error_type": "Grammar",
                "original_fragment": orig,
                "corrected_fragment": corr,
                "explanation": explanation
            })
            corrected = re.sub(pattern, replacement, corrected, flags=re.IGNORECASE)

    # 4. Các lỗi chính tả phổ biến (Common Misspellings)
    misspellings = {
        r'\bteh\b': ('the', "Chính tả từ 'the'"),
        r'\brecieve\b': ('receive', "Quy tắc chính tả: 'i' trước 'e', ngoại trừ sau 'c' -> 'receive'"),
        r'\buntill\b': ('until', "Từ 'until' chỉ có một chữ 'l'"),
        r'\bbeautifull\b': ('beautiful', "Từ 'beautiful' có đuôi '-ful' chỉ một chữ 'l'"),
        r'\balot\b': ('a lot', "'a lot' gồm 2 từ riêng biệt"),
    }
    for pattern, (rep, expl) in misspellings.items():
        if re.search(pattern, corrected, re.IGNORECASE):
            match = re.search(pattern, corrected, re.IGNORECASE)
            orig = match.group(0)
            errors.append({
                "error_type": "Spelling",
                "original_fragment": orig,
                "corrected_fragment": rep,
                "explanation": expl
            })
            corrected = re.sub(pattern, rep, corrected, flags=re.IGNORECASE)

    # 5. Viết hoa ký tự đầu tiên nếu chưa viết hoa
    if corrected and corrected[0].islower():
        errors.append({
            "error_type": "Punctuation",
            "original_fragment": corrected[:1],
            "corrected_fragment": corrected[:1].upper(),
            "explanation": "Đầu câu cần viết hoa chữ cái đầu tiên."
        })
        corrected = corrected[0].upper() + corrected[1:]

    # 6. Thêm dấu chấm cuối câu nếu thiếu
    if corrected and corrected[-1] not in ['.', '!', '?']:
        corrected = corrected + "."

    # 7. Tính điểm tổng quan & IELTS Band ước lượng
    word_count = len(text.split())
    error_count = len(errors)
    
    # Tính điểm: Trừ điểm theo tỷ lệ lỗi / số từ
    if word_count == 0:
        overall_score = 0
        band = "0.0"
    else:
        error_penalty = min(50, error_count * 10)
        length_bonus = min(20, int(word_count / 10) * 2)
        overall_score = max(30, min(100, 80 - error_penalty + length_bonus))
        
        if overall_score >= 90:
            band = "8.0 - 8.5"
        elif overall_score >= 80:
            band = "7.0 - 7.5"
        elif overall_score >= 70:
            band = "6.5"
        elif overall_score >= 60:
            band = "5.5 - 6.0"
        elif overall_score >= 50:
            band = "5.0"
        else:
            band = "4.0 - 4.5"

    suggestions = [
        "Sử dụng thêm các liên từ chỉ sự tương phản như 'However', 'Furthermore', 'Consequently' để bài viết mạch lạc hơn.",
        "Thay thế các từ đơn giản như 'good' -> 'beneficial/exceptional', 'bad' -> 'detrimental/unfavorable'."
    ]

    return {
        "overall_score": overall_score,
        "estimated_band": band,
        "corrected_text": corrected,
        "errors": errors,
        "vocabulary_suggestions": suggestions
    }

def evaluate_writing_with_llm(text: str) -> Optional[Dict[str, Any]]:
    """Gọi Gemini API hoặc OpenAI API để chấm bài viết và phân tích ngữ pháp"""
    # 1. Sử dụng Google Gemini nếu có GEMINI_API_KEY
    if settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip():
        try:
            from google import genai
            client = genai.Client(api_key=settings.GEMINI_API_KEY.strip())

            prompt = f"""You are an expert IELTS examiner and English Grammar Correction specialist.
Analyze the following student writing:
"{text}"

Return ONLY a valid JSON object matching this schema:
{{
  "overall_score": <int 0-100>,
  "estimated_band": "<e.g. 6.5>",
  "corrected_text": "<full improved and natural version>",
  "errors": [
    {{
      "error_type": "<Grammar|Spelling|Punctuation|Vocabulary|Capitalization>",
      "original_fragment": "<error part>",
      "corrected_fragment": "<corrected part>",
      "explanation": "<Clear Vietnamese explanation of the mistake>"
    }}
  ],
  "vocabulary_suggestions": ["<suggestion 1 in Vietnamese>", "<suggestion 2 in Vietnamese>"]
}}"""
            response = None
            for model_name in ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"]:

                try:
                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config={"response_mime_type": "application/json"}
                    )
                    if response and response.text:
                        return json.loads(response.text)
                except Exception as m_err:
                    continue
        except Exception as e:
            print(f"[Warning] Gemini Writing API failed, checking OpenAI: {e}")

    # 2. Sử dụng OpenAI nếu có OPENAI_API_KEY
    if settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip():
        try:
            from openai import OpenAI
            client = OpenAI(api_key=settings.OPENAI_API_KEY)
            
            prompt = f"""You are an expert IELTS examiner and English Grammar Correction specialist.
Analyze the following student writing:
"{text}"

Return ONLY a valid JSON object matching this schema:
{{
  "overall_score": <int 0-100>,
  "estimated_band": "<e.g. 6.5>",
  "corrected_text": "<full improved version>",
  "errors": [
    {{
      "error_type": "<Grammar|Spelling|Punctuation|Vocabulary>",
      "original_fragment": "<error part>",
      "corrected_fragment": "<corrected part>",
      "explanation": "<Vietnamese explanation of the mistake>"
    }}
  ],
  "vocabulary_suggestions": ["<suggestion 1>", "<suggestion 2>"]
}}"""
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0.3
            )
            content = response.choices[0].message.content
            return json.loads(content)
        except Exception as e:
            print(f"[Warning] OpenAI Writing API failed, falling back to rule engine: {e}")

    return None

def analyze_and_save_writing(
    db: Session,
    user_id: int,
    original_text: str,
    lesson_id: Optional[int] = None
) -> WritingResultResponse:
    """Đánh giá bài viết, sửa lỗi và lưu kết quả vào MySQL Aiven"""
    # 1. Thử gọi LLM trước nếu có cấu hình API Key, nếu không dùng Rule Engine
    eval_result = evaluate_writing_with_llm(original_text)
    if not eval_result:
        eval_result = evaluate_writing_with_rules(original_text)

    # 2. Đóng gói errors_json để lưu trữ vào MySQL JSON column
    errors_data = {
        "errors": eval_result.get("errors", []),
        "vocabulary_suggestions": eval_result.get("vocabulary_suggestions", [])
    }

    # 3. Lưu vào bảng writing_results
    writing_record = WritingResult(
        user_id=user_id,
        lesson_id=lesson_id,
        original_text=original_text,
        corrected_text=eval_result.get("corrected_text", original_text),
        overall_score=eval_result.get("overall_score", 60),
        estimated_band=eval_result.get("estimated_band", "6.0"),
        errors_json=errors_data
    )
    db.add(writing_record)
    db.commit()
    db.refresh(writing_record)

    errors_list = [
        WritingErrorDetail(**err) for err in eval_result.get("errors", [])
    ]

    return WritingResultResponse(
        id=writing_record.id,
        user_id=writing_record.user_id,
        lesson_id=writing_record.lesson_id,
        original_text=writing_record.original_text,
        corrected_text=writing_record.corrected_text,
        overall_score=writing_record.overall_score,
        estimated_band=writing_record.estimated_band,
        errors=errors_list,
        vocabulary_suggestions=eval_result.get("vocabulary_suggestions", []),
        created_at=writing_record.created_at
    )

