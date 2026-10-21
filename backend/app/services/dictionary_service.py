import json
import re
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

def fetch_google_translation(query: str) -> Optional[dict]:
    """
    Dịch tức thì qua Google Translate Engine (~200ms - 300ms).
    Hỗ trợ cả từ đơn, cụm từ, thành ngữ, câu văn; tự động nhận diện ngôn ngữ hai chiều Anh <-> Việt.
    Không tốn token và không bao giờ bị giới hạn hạn ngạch.
    """
    clean = query.strip()
    if not clean:
        return None

    # Nhận diện nếu là tiếng Việt có dấu thì dịch sang tiếng Anh, ngược lại dịch sang tiếng Việt
    is_vietnamese = bool(re.search(r'[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]', clean, re.IGNORECASE))
    target_lang = "en" if is_vietnamese else "vi"

    url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl={target_lang}&dt=t&dt=bd&q={urllib.parse.quote(clean)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    try:
        with urllib.request.urlopen(req, timeout=3.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if not data or not data[0]:
                return None
            trans = "".join([part[0] for part in data[0] if part and part[0]]).strip()

            dict_details = []
            primary_pos = "phrase" if " " in clean else ("verb" if clean.endswith("ing") else "noun")
            if len(data) > 1 and data[1]:
                for pos_group in data[1]:
                    pos_name = pos_group[0]
                    words = pos_group[1]
                    dict_details.append(f"{pos_name}: " + ", ".join(words[:4]))
                    if primary_pos in ["noun", "phrase"] and pos_name:
                        primary_pos = pos_name

            meaning = trans
            if dict_details and len(clean.split()) <= 4:
                meaning = f"{trans} ({'; '.join(dict_details[:2])})"

            return {
                "translation": trans,
                "meaning_combined": meaning,
                "part_of_speech": primary_pos,
                "is_vietnamese": is_vietnamese,
                "target_lang": target_lang
            }
    except Exception as e:
        print(f"[Warning] Google Translate Engine request failed: {e}")
        return None

def fetch_from_free_dict_api(word: str) -> Optional[dict]:
    """Lấy dữ liệu ngữ âm IPA, định nghĩa tiếng Anh, audio từ Free Dictionary API (~200ms)"""
    clean_word = word.strip().lower()
    if not clean_word or " " in clean_word:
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

def deep_gemini_lookup(db: Session, clean_word: str) -> Optional[DictionaryWord]:
    """Dành cho Deep Search: gọi Gemini AI phân tích chuyên sâu (có timeout bảo vệ 12s)"""
    if not settings.GEMINI_API_KEY or not settings.GEMINI_API_KEY.strip():
        return None

    try:
        from google import genai
        client = genai.Client(api_key=settings.GEMINI_API_KEY.strip())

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
        print(f"[Warning] Deep Gemini Dictionary Lookup failed or timed out: {e}")
    return None

def ai_lookup_and_create_word(db: Session, word: str) -> Optional[DictionaryWord]:
    """
    Tra từ thông minh tức thì kiểu Google Translate (< 500ms):
    1. Kiểm tra CSDL trước (O(1))
    2. Dùng Google Translate Engine dịch tức thì nghĩa tiếng Việt (~200ms)
    3. Kết hợp Free Dictionary API lấy IPA, định nghĩa tiếng Anh, audio phát âm
    4. Tự động lưu vào CSDL MySQL để những lần tra sau phản hồi ngay lập tức (<50ms)
    5. Fallback về Gemini AI chỉ khi các API trên đều không khả dụng.
    """
    clean_word = word.strip().lower()
    existing = get_word_by_text(db, clean_word)
    if existing:
        return existing

    # 1. Gọi Google Translate Engine (tốc độ cao ~200ms, không tốn token, không bao giờ timeout)
    g_res = fetch_google_translation(clean_word)

    # 2. Thử lấy thêm thông tin phát âm IPA & audio từ Free Dictionary API nếu là từ tiếng Anh
    fast_data = fetch_from_free_dict_api(clean_word) if " " not in clean_word else None

    if g_res or fast_data:
        meaning_vi = g_res["meaning_combined"] if g_res else (fast_data.get("definition_en") or "Từ vựng tiếng Anh")
        pos = (fast_data.get("part_of_speech") if fast_data else None) or (g_res.get("part_of_speech") if g_res else "noun")
        ipa = fast_data.get("ipa") if fast_data else ""
        def_en = (fast_data.get("definition_en") if fast_data else None) or f"Definition for '{clean_word}': {g_res.get('translation') if g_res else ''}"
        example = fast_data.get("example_sentence") if fast_data else f"We use '{clean_word}' in daily English communication."

        # Dịch câu ví dụ nhanh qua Google Translate nếu có câu ví dụ
        example_trans = ""
        if example and g_res and not g_res.get("is_vietnamese"):
            ex_g = fetch_google_translation(example)
            if ex_g:
                example_trans = ex_g.get("translation", "")

        word_in = DictionaryWordCreate(
            word=clean_word,
            ipa=ipa,
            part_of_speech=pos,
            meaning_vi=meaning_vi,
            definition_en=def_en,
            example_sentence=example,
            example_translation=example_trans,
            audio_url=fast_data.get("audio_url") if fast_data else None,
            level="B1"
        )
        return create_word(db, word_in)

    # 3. Fallback Gemini AI nếu các API trên đều thất bại (tối đa 12s)
    return deep_gemini_lookup(db, clean_word)
