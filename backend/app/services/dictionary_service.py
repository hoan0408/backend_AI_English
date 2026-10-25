import json
import re
import urllib.request
import urllib.parse
import concurrent.futures
import difflib
from datetime import datetime
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_, case
from app.core.config import settings
from app.models.dictionary import DictionaryWord, UserSearchHistory
from app.schemas.dictionary import DictionaryWordCreate

# Fast in-memory cache to answer repeated lookups in 0.1ms without hitting Cloud MySQL
_search_cache = {}

# In-memory word list for sub-millisecond typo detection
_all_vocab_words: Optional[List[str]] = None

COMMON_TYPOS = {
    "helo": "hello",
    "hellow": "hello",
    "sympthy": "sympathy",
    "sympthon": "symptom",
    "sympthom": "symptom",
    "sympthoms": "symptoms",
    "teh": "the",
    "wrok": "work",
    "writting": "writing",
    "definately": "definitely",
    "definate": "definite",
    "definetly": "definitely",
    "langauge": "language",
    "fluncy": "fluency",
    "resiliant": "resilient",
    "recieve": "receive",
    "recieved": "received",
    "seperate": "separate",
    "untill": "until",
    "truely": "truly",
    "occured": "occurred",
    "occuring": "occurring",
    "beleive": "believe",
    "belive": "believe",
    "goverment": "government",
    "enviroment": "environment",
    "accomodate": "accommodate",
    "tommorow": "tomorrow",
    "tomorow": "tomorrow",
    "recommand": "recommend",
    "sucess": "success",
    "succesful": "successful",
    "pronounciation": "pronunciation",
    "pronounciate": "pronounce",
    "neccessary": "necessary",
    "necessery": "necessary",
    "embarass": "embarrass",
    "maintainance": "maintenance",
    "experiance": "experience",
    "libary": "library",
    "colleague": "colleague",
    "collaegue": "colleague",
    "knowlege": "knowledge",
    "occassion": "occasion",
    "fourty": "forty",
    "calender": "calendar",
    "grammer": "grammar",
    "seige": "siege",
    "peice": "piece",
    "acheive": "achieve",
    "buisness": "business",
    "busines": "business",
    "wierd": "weird",
    "foriegn": "foreign",
    "freind": "friend",
    "thier": "their",
    "begining": "beginning",
    "existense": "existence",
    "persue": "pursue",
    "refered": "referred",
}

def get_all_vocab_words(db: Session) -> List[str]:
    global _all_vocab_words
    if _all_vocab_words is None:
        rows = db.query(DictionaryWord.word).all()
        _all_vocab_words = [r[0].strip().lower() for r in rows if r[0]]
    return _all_vocab_words

def check_spelling_suggestion(db: Session, keyword: str) -> Optional[str]:
    """
    Phát hiện và gợi ý từ đúng cho lỗi chính tả (autocorrect / spell-suggestion):
    1. Ưu tiên danh sách COMMON_TYPOS đối với các lỗi phổ biến (helo -> hello, sympthy -> sympathy).
    2. Nếu từ chưa có trong CSDL, dùng difflib đối chiếu 3,000+ từ vựng chuẩn (< 4ms).
    """
    clean = keyword.strip().lower()
    if not clean or len(clean) < 3 or " " in clean:
        return None

    # Ưu tiên các lỗi chính tả phổ biến hoặc các từ bị nhầm lẫn
    if clean in COMMON_TYPOS:
        return COMMON_TYPOS[clean]

    all_words = get_all_vocab_words(db)
    # Nếu từ đã tồn tại chuẩn trong CSDL, không cần sửa
    if clean in all_words:
        return None

    # Tìm kiếm từ vựng gần đúng nhất với độ tương đồng >= 0.74
    matches = difflib.get_close_matches(clean, all_words, n=1, cutoff=0.74)
    if matches and matches[0] != clean:
        return matches[0]

    return None

def word_to_dict(w: DictionaryWord) -> dict:
    if isinstance(w, dict):
        return dict(w)
    return {
        "id": w.id,
        "word": w.word,
        "ipa": w.ipa,
        "part_of_speech": w.part_of_speech,
        "meaning_vi": w.meaning_vi,
        "definition_en": w.definition_en,
        "example_sentence": w.example_sentence,
        "example_translation": w.example_translation,
        "audio_url": w.audio_url,
        "level": w.level or "A1",
        "created_at": w.created_at,
        "suggested_correction": getattr(w, "suggested_correction", None),
        "original_query": getattr(w, "original_query", None),
    }

def search_words(db: Session, keyword: str, limit: int = 20) -> List[dict]:
    """
    Tìm kiếm từ điển siêu tốc với 1 round-trip duy nhất:
    1. Kiểm tra cache bộ nhớ RAM trước (< 0.1ms)
    2. Một truy vấn SQL duy nhất kết hợp ORDER BY CASE (Exact -> Prefix -> Contains)
    3. Trả về dict thuần túy để tránh lỗi DetachedInstanceError khi session đóng/commit
    """
    clean_kw = keyword.strip()
    if not clean_kw:
        return []

    cache_key = clean_kw.lower()
    if cache_key in _search_cache:
        return [dict(x) for x in _search_cache[cache_key][:limit]]

    # Một câu truy vấn duy nhất với ORDER BY CASE tối ưu Index
    results = (
        db.query(DictionaryWord)
        .filter(
            or_(
                DictionaryWord.word.ilike(f"{clean_kw}%"),
                DictionaryWord.word.ilike(f"%{clean_kw}%"),
                DictionaryWord.meaning_vi.ilike(f"%{clean_kw}%")
            )
        )
        .order_by(
            case(
                (DictionaryWord.word.ilike(clean_kw), 1),
                (DictionaryWord.word.ilike(f"{clean_kw}%"), 2),
                else_=3
            ),
            DictionaryWord.word.asc()
        )
        .limit(limit)
        .all()
    )

    dict_results = [word_to_dict(w) for w in results]

    if dict_results:
        _search_cache[cache_key] = dict_results
        if len(_search_cache) > 2000:
            _search_cache.pop(next(iter(_search_cache)))

    return [dict(x) for x in dict_results]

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

    # Cập nhật ngay vào cache bộ nhớ RAM dưới dạng dict an toàn
    _search_cache[word_in.word.strip().lower()] = [word_to_dict(word_obj)]
    return word_obj

def record_search_history(db: Session, user_id: int, word_id: int) -> UserSearchHistory:
    existing = db.query(UserSearchHistory).filter(
        UserSearchHistory.user_id == user_id,
        UserSearchHistory.word_id == word_id
    ).first()
    if existing:
        existing.searched_at = datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return existing
    history = UserSearchHistory(user_id=user_id, word_id=word_id)
    db.add(history)
    db.commit()
    db.refresh(history)
    return history

def get_user_search_history(db: Session, user_id: int, limit: int = 15) -> List[UserSearchHistory]:
    records = (
        db.query(UserSearchHistory)
        .filter(UserSearchHistory.user_id == user_id)
        .order_by(UserSearchHistory.searched_at.desc())
        .limit(limit * 3)
        .all()
    )
    seen_words = set()
    unique_records = []
    for r in records:
        if r.word_id not in seen_words:
            seen_words.add(r.word_id)
            unique_records.append(r)
            if len(unique_records) >= limit:
                break
    return unique_records

def fetch_google_translation(query: str) -> Optional[dict]:
    """
    Dịch tức thì qua Google Translate Engine (~200ms - 300ms).
    Hỗ trợ từ, cụm từ, thành ngữ, câu; tự động nhận diện ngôn ngữ hai chiều Anh <-> Việt.
    """
    clean = query.strip()
    if not clean:
        return None

    is_vietnamese = bool(re.search(r'[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]', clean, re.IGNORECASE))
    target_lang = "en" if is_vietnamese else "vi"

    url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl={target_lang}&dt=t&dt=bd&q={urllib.parse.quote(clean)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    try:
        with urllib.request.urlopen(req, timeout=2.5) as resp:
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
        with urllib.request.urlopen(req, timeout=2.0) as resp:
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
    """Dành cho Deep Search: gọi Gemini AI phân tích chuyên sâu (có timeout bảo vệ 10s)"""
    if not settings.GEMINI_API_KEY or not settings.GEMINI_API_KEY.strip():
        return None

    try:
        from google import genai
        client = genai.Client(api_key=settings.GEMINI_API_KEY.strip())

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
            data = future.result(timeout=10.0)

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
    Tra từ thông minh tức thì song song (< 350ms):
    1. Kiểm tra CSDL trước (O(1))
    2. Chạy song song Google Translate + Free Dictionary API
    3. Tự động lưu vào CSDL MySQL & memory cache
    4. Fallback về Gemini AI chỉ khi các API trên đều không khả dụng.
    """
    clean_word = word.strip().lower()
    existing = get_word_by_text(db, clean_word)
    if existing:
        return existing

    # 1. Chạy song song Google Translate Engine và Free Dictionary API để tối ưu thời gian (max 250ms)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        f_google = executor.submit(fetch_google_translation, clean_word)
        f_dict = executor.submit(fetch_from_free_dict_api, clean_word) if " " not in clean_word else None

        g_res = f_google.result()
        fast_data = f_dict.result() if f_dict else None

    if g_res or fast_data:
        meaning_vi = g_res["meaning_combined"] if g_res else (fast_data.get("definition_en") or "Từ vựng tiếng Anh")
        pos = (fast_data.get("part_of_speech") if fast_data else None) or (g_res.get("part_of_speech") if g_res else "noun")
        ipa = fast_data.get("ipa") if fast_data else ""
        def_en = (fast_data.get("definition_en") if fast_data else None) or f"Definition for '{clean_word}': {g_res.get('translation') if g_res else ''}"
        example = fast_data.get("example_sentence") if fast_data else f"We use '{clean_word}' in daily English communication."

        # Dịch câu ví dụ nhanh qua Google Translate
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

    return deep_gemini_lookup(db, clean_word)
