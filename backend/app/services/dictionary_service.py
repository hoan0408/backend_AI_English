import json
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.core.config import settings
from app.models.dictionary import DictionaryWord, UserSearchHistory
from app.schemas.dictionary import DictionaryWordCreate

def search_words(db: Session, keyword: str, limit: int = 20) -> List[DictionaryWord]:
    """Tìm kiếm từ điển theo từ vựng hoặc nghĩa tiếng Việt"""
    query = db.query(DictionaryWord).filter(
        or_(
            DictionaryWord.word.ilike(f"{keyword}%"),
            DictionaryWord.word.ilike(f"%{keyword}%"),
            DictionaryWord.meaning_vi.ilike(f"%{keyword}%")
        )
    )
    return query.order_by(DictionaryWord.word.asc()).limit(limit).all()

def get_word_by_id(db: Session, word_id: int) -> Optional[DictionaryWord]:
    return db.query(DictionaryWord).filter(DictionaryWord.id == word_id).first()

def get_word_by_text(db: Session, word: str) -> Optional[DictionaryWord]:
    return db.query(DictionaryWord).filter(DictionaryWord.word.ilike(word)).first()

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
        level=word_in.level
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

def ai_lookup_and_create_word(db: Session, word: str) -> Optional[DictionaryWord]:
    """Tra từ thông minh bằng AI Gemini: nếu từ chưa có trong DB, AI sẽ tự động phân tích nghĩa, IPA, ví dụ và lưu lại"""
    clean_word = word.strip().lower()
    existing = get_word_by_text(db, clean_word)
    if existing:
        return existing

    if not settings.GEMINI_API_KEY or not settings.GEMINI_API_KEY.strip():
        return None

    try:
        from google import genai
        client = genai.Client(api_key=settings.GEMINI_API_KEY.strip())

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

        for model_name in ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"]:

            try:
                res = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config={"response_mime_type": "application/json"}
                )
                if res and res.text:
                    data = json.loads(res.text)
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
            except Exception:
                continue
    except Exception as e:
        print(f"[Warning] AI Dictionary Lookup failed: {e}")
    return None

