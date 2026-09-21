from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_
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

