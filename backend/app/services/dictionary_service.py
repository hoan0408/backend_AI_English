import json
import urllib.request
import urllib.parse
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.core.config import settings
from app.models.dictionary import DictionaryWord, UserSearchHistory
from app.schemas.dictionary import DictionaryWordCreate

def search_words(db: Session, keyword: str, limit: int = 20) -> List[DictionaryWord]:
    """
    Tìm kiếm từ điển thông minh và tối ưu tốc độ:
    1. Tìm chính xác (Exact match) - ưu tiên vị trí đầu tiên
    2. Tìm tiền tố (Prefix match) - gợi ý bắt đầu bằng từ khóa
    3. Tìm chứa từ hoặc nghĩa tiếng Việt (Contains & Meaning match)
    """
    clean_kw = keyword.strip()
    if not clean_kw:
        return []

    # 1. Tìm chính xác từ tiếng Anh (Exact match - nhanh nhất với Index)
    exact_matches = db.query(DictionaryWord).filter(DictionaryWord.word.ilike(clean_kw)).all()

    # 2. Tìm tiền tố từ tiếng Anh (Prefix: word%)
    prefix_matches = (
        db.query(DictionaryWord)
        .filter(DictionaryWord.word.ilike(f"{clean_kw}%"))
        .order_by(DictionaryWord.word.asc())
        .limit(limit)
        .all()
    )

    # 3. Tìm chứa từ hoặc nghĩa tiếng Việt nếu danh sách chưa đầy
    other_matches = []
    if len(prefix_matches) < limit:
        remaining = limit - len(prefix_matches)
        other_matches = (
            db.query(DictionaryWord)
            .filter(
                or_(
                    DictionaryWord.word.ilike(f"%{clean_kw}%"),
                    DictionaryWord.meaning_vi.ilike(f"%{clean_kw}%")
                )
            )
            .limit(remaining)
            .all()
        )

    # Ghép và loại bỏ trùng lặp, đảm bảo thứ tự ưu tiên
    seen_ids = set()
    results = []
    for w in exact_matches + prefix_matches + other_matches:
        if w.id not in seen_ids:
            seen_ids.add(w.id)
            results.append(w)
            if len(results) >= limit:
                break

    return results

def get_word_by_id(db: Session, word_id: int) -> Optional[DictionaryWord]:
    return db.query(DictionaryWord).filter(DictionaryWord.id == word_id).first()

def get_word_by_text(db: Session, word: str) -> Optional[DictionaryWord]:
    clean = word.strip().lower()
    return db.query(DictionaryWord).filter(DictionaryWord.word.ilike(clean)).first()

def create_word(db: Session, word_in: DictionaryWordCreate) -> DictionaryWord:
    word_obj = DictionaryWord(
        word=word_in.word.strip(),
        ipa=word_in.ipa,
        part_of_speech=word_in.part_of_speech,
        meaning_vi=word_in.meaning_vi,
        definition_en=word_in.definition_en,
        example_sentence=word_in.example_sentence,
        example_translation=word_in.example_translation,
        audio_url=word_in.audio_url,
        level=word_in.level or "A1"
    )
    db.add(word_obj)
    db.commit()
    db.refresh(word_obj)
    return word_obj

def record_search_history(db: Session, user_id: int, word_id: int) -> UserSearchHistory:
    history = UserSearchHistory(user_id=user_id, word_id=word_id)
    db.add(history)
    db.commit()
    db.refresh(history)
    return history

def get_user_search_history(db: Session, user_id: int, limit: int = 15) -> List[UserSearchHistory]:
    return (
        db.query(UserSearchHistory)
        .filter(UserSearchHistory.user_id == user_id)
        .order_by(UserSearchHistory.searched_at.desc())
        .limit(limit)
        .all()
    )

def fetch_from_free_dict_api(word: str) -> Optional[dict]:
    """Lấy dữ liệu từ điển tức thì từ Free Dictionary API (~200ms - 400ms)"""
    clean_word = word.strip().lower()
    if not clean_word or ' ' in clean_word:
        return None
    url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(clean_word)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    try:
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if not data or not isinstance(data, list):
                return None
            entry = data[0]
            ipa = entry.get("phonetic")
            audio_url = None
            if entry.get("phonetics"):
                for p in entry["phonetics"]:
                    if not ipa and p.get("text"):
                        ipa = p.get("text")
                    if not audio_url and p.get("audio"):
                        audio_url = p.get("audio")

            meanings = entry.get("meanings", [])
            pos = meanings[0].get("partOfSpeech") if meanings else "noun"
            definition = None
            example = None
            for m in meanings:
                for d in m.get("definitions", []):
                    if not definition and d.get("definition"):
                        definition = d.get("definition")
                    if not example and d.get("example"):
                        example = d.get("example")
                    if definition and example:
                        break
                if definition and example:
                    break

            return {
                "word": clean_word,
                "ipa": ipa or "",
                "part_of_speech": pos,
                "definition_en": definition or "",
                "example_sentence": example or "",
                "audio_url": audio_url or "",
            }
    except Exception:
        return None

def translate_word_quick_gemini(client, word: str, definition_en: str, example_en: str) -> tuple[str, str]:
    """Dịch nhanh nghĩa tiếng Việt và câu ví dụ bằng Gemini với prompt cực ngắn và timeout 5s để không bao giờ bị treo request"""
    import concurrent.futures

    def _call():
        prompt = (
            f"Dịch từ tiếng Anh \"{word}\" (định nghĩa: {definition_en}) và câu ví dụ: \"{example_en}\" sang tiếng Việt ngắn gọn, chuẩn xác.\n"
            f"Chỉ trả về JSON thuần:\n"
            f'{{"meaning_vi": "nghĩa ngắn gọn", "example_translation": "bản dịch ví dụ"}}'
        )
        res = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config={"response_mime_type": "application/json"}
        )
        if res and res.text:
            data = json.loads(res.text.strip())
            return data.get("meaning_vi", "Nghĩa tiếng Anh"), data.get("example_translation", "")
        return "Nghĩa từ tiếng Anh", ""

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_call)
            return future.result(timeout=5.0)
    except Exception as e:
        print(f"[Warning] Quick translate Gemini timed out or failed: {e}")
    return "Nghĩa từ tiếng Anh", ""

def ai_lookup_and_create_word(db: Session, word: str) -> Optional[DictionaryWord]:
    """
    Tra từ thông minh đa tầng:
    1. Kiểm tra CSDL trước (O(1))
    2. Gọi Free Dictionary API (phản hồi siêu nhanh ~200ms)
    3. Dùng Gemini AI dịch nhanh nghĩa tiếng Việt hoặc sinh toàn diện nếu từ hiếm/thành ngữ
    4. Tự động lưu vào CSDL để lần tra sau tức thì.
    """
    clean_word = word.strip().lower()
    existing = get_word_by_text(db, clean_word)
    if existing:
        return existing

    client = None
    if settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip():
        try:
            from google import genai
            client = genai.Client(api_key=settings.GEMINI_API_KEY.strip())
        except Exception:
            client = None

    # Bước 1: Thử Free Dictionary API trước (nhanh hơn rất nhiều so với gọi LLM sinh từ đầu)
    fast_data = fetch_from_free_dict_api(clean_word)
    if fast_data:
        meaning_vi = "Từ vựng tiếng Anh"
        example_trans = ""
        if client:
            meaning_vi, example_trans = translate_word_quick_gemini(
                client,
                clean_word,
                fast_data.get("definition_en", ""),
                fast_data.get("example_sentence", "")
            )

        word_in = DictionaryWordCreate(
            word=fast_data["word"],
            ipa=fast_data.get("ipa"),
            part_of_speech=fast_data.get("part_of_speech"),
            meaning_vi=meaning_vi,
            definition_en=fast_data.get("definition_en"),
            example_sentence=fast_data.get("example_sentence"),
            example_translation=example_trans,
            audio_url=fast_data.get("audio_url"),
            level="B1"
        )
        return create_word(db, word_in)

    # Bước 2: Nếu Free Dictionary API không có (cụm từ, thành ngữ hoặc tiếng Việt), gọi Gemini AI có timeout bảo vệ 12s
    if not client:
        return None

    try:
        import concurrent.futures

        def _call_gemini_full():
            prompt = f"""Provide a comprehensive English dictionary entry for the English word or phrase: "{clean_word}".
Return ONLY a valid JSON object matching this schema:
{{
  "word": "{clean_word}",
  "ipa": "<IPA phonetic transcription e.g. /.../>",
  "part_of_speech": "<noun|verb|adjective|adverb|preposition|conjunction|idiom>",
  "meaning_vi": "<Accurate, natural Vietnamese translation>",
  "definition_en": "<Clear English definition>",
  "example_sentence": "<A natural, real-world example sentence>",
  "example_translation": "<Vietnamese translation of the example sentence>",
  "level": "<A1|A2|B1|B2|C1|C2>"
}}"""

            res = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config={"response_mime_type": "application/json"}
            )
            if res and res.text:
                return json.loads(res.text)
            return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_call_gemini_full)
            data = future.result(timeout=12.0)

        if data:
            word_in = DictionaryWordCreate(
                word=data.get("word", clean_word),
                ipa=data.get("ipa"),
                part_of_speech=data.get("part_of_speech"),
                meaning_vi=data.get("meaning_vi", "Đang cập nhật"),
                definition_en=data.get("definition_en"),
                example_sentence=data.get("example_sentence"),
                example_translation=data.get("example_translation"),
                level=data.get("level", "B1")
            )
            return create_word(db, word_in)
    except Exception as e:
        print(f"[Warning] AI Dictionary Lookup failed or timed out: {e}")
    return None
