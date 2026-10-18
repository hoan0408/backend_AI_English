from datetime import datetime, timedelta
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from app.models.flashcard import FlashcardDeck, Flashcard, UserFlashcardProgress, FlashcardStatusEnum
from app.schemas.flashcard import FlashcardDeckCreate, FlashcardCreate

# Khoảng thời gian ôn tập ngắt quãng (Spaced Repetition System - Leitner box)
BOX_INTERVALS = {
    1: timedelta(days=1),    # Hộp 1: Ôn sau 1 ngày
    2: timedelta(days=3),    # Hộp 2: Ôn sau 3 ngày
    3: timedelta(days=7),    # Hộp 3: Ôn sau 7 ngày
    4: timedelta(days=14),   # Hộp 4: Ôn sau 14 ngày
    5: timedelta(days=30),   # Hộp 5: Thành thạo (ôn sau 30 ngày)
}

def get_decks(
    db: Session,
    user_id: Optional[int] = None,
    lesson_id: Optional[int] = None
) -> List[FlashcardDeck]:
    """Lấy danh sách các bộ thẻ: các bộ public hoặc bộ riêng của user"""
    query = db.query(FlashcardDeck)
    if lesson_id:
        query = query.filter(FlashcardDeck.lesson_id == lesson_id)
    if user_id:
        query = query.filter(or_(FlashcardDeck.is_public == True, FlashcardDeck.user_id == user_id))
    else:
        query = query.filter(FlashcardDeck.is_public == True)
    return query.order_by(FlashcardDeck.id.asc()).all()

def get_deck_by_id(db: Session, deck_id: int) -> Optional[FlashcardDeck]:
    return db.query(FlashcardDeck).filter(FlashcardDeck.id == deck_id).first()

def create_deck(db: Session, user_id: int, deck_in: FlashcardDeckCreate) -> FlashcardDeck:
    deck = FlashcardDeck(
        user_id=user_id,
        lesson_id=deck_in.lesson_id,
        title=deck_in.title,
        description=deck_in.description,
        is_public=deck_in.is_public,
        total_cards=0
    )
    db.add(deck)
    db.commit()
    db.refresh(deck)
    return deck

def resolve_ipa(db: Session, word: str, provided_ipa: Optional[str] = None) -> Optional[str]:
    if provided_ipa and provided_ipa.strip():
        return provided_ipa.strip().strip('/')
    word_clean = word.strip() if word else ""
    if not word_clean:
        return None
    try:
        from app.models.dictionary import DictionaryWord
        from sqlalchemy import func
        dict_word = db.query(DictionaryWord).filter(func.lower(DictionaryWord.word) == word_clean.lower()).first()
        if dict_word and dict_word.ipa:
            clean = dict_word.ipa.strip().strip('/')
            if clean:
                return clean
    except Exception:
        pass
    try:
        import eng_to_ipa
        converted = eng_to_ipa.convert(word_clean).strip().strip('/')
        if converted and not converted.endswith('*'):
            return converted
    except Exception:
        pass
    return None

def add_card_to_deck(db: Session, deck_id: int, card_in: FlashcardCreate) -> Flashcard:
    ipa = resolve_ipa(db, card_in.word, card_in.ipa)
    card = Flashcard(
        deck_id=deck_id,
        word=card_in.word,
        ipa=ipa,
        meaning=card_in.meaning,
        hint_example=card_in.hint_example,
        image_url=card_in.image_url,
        audio_url=card_in.audio_url
    )
    db.add(card)
    
    # Cập nhật số lượng thẻ trong deck
    deck = db.query(FlashcardDeck).filter(FlashcardDeck.id == deck_id).first()
    if deck:
        deck.total_cards += 1

    db.commit()
    db.refresh(card)
    return card

def get_cards_to_review(db: Session, user_id: int, deck_id: Optional[int] = None, all_cards: bool = True) -> List[Flashcard]:
    """Lấy danh sách thẻ Flashcard: mặc định trả về tất cả thẻ kèm trạng thái nhắc nhở và tiến độ học"""
    now = datetime.utcnow()
    query = db.query(Flashcard, UserFlashcardProgress).join(FlashcardDeck).outerjoin(
        UserFlashcardProgress,
        and_(UserFlashcardProgress.flashcard_id == Flashcard.id,
             UserFlashcardProgress.user_id == user_id)
    ).filter(
        or_(FlashcardDeck.is_public == True, FlashcardDeck.user_id == user_id)
    )
    if deck_id:
        query = query.filter(Flashcard.deck_id == deck_id)
        
    if not all_cards:
        query = query.filter(
            or_(UserFlashcardProgress.id.is_(None),
                UserFlashcardProgress.next_review_at.is_(None),
                UserFlashcardProgress.next_review_at <= now)
        )
        
    results = query.order_by(Flashcard.id.asc()).all()
    cards_out = []
    for card, progress in results:
        status_val = "LEARNING"
        if progress and progress.status:
            status_val = progress.status.value if hasattr(progress.status, "value") else str(progress.status)
        setattr(card, "status", status_val)
        setattr(card, "box_level", progress.box_level if progress else 1)
        setattr(card, "next_review_at", progress.next_review_at if progress else None)
        setattr(card, "last_reviewed_at", progress.last_reviewed_at if progress else None)
        setattr(card, "has_reminder", bool(progress and progress.next_review_at and status_val == "LEARNING"))
        cards_out.append(card)
    return cards_out

def review_card(db: Session, user_id: int, flashcard_id: int, is_remembered: bool) -> UserFlashcardProgress:
    """Cập nhật trạng thái ghi nhớ của thẻ theo thuật toán Leitner Spaced Repetition"""
    now = datetime.utcnow()
    progress = db.query(UserFlashcardProgress).filter(
        UserFlashcardProgress.user_id == user_id,
        UserFlashcardProgress.flashcard_id == flashcard_id
    ).first()

    if not progress:
        progress = UserFlashcardProgress(
            user_id=user_id,
            flashcard_id=flashcard_id,
            box_level=1,
            review_count=0
        )
        db.add(progress)

    progress.review_count += 1
    progress.last_reviewed_at = now

    if is_remembered:
        # Nếu nhớ: tăng cấp hộp (tối đa cấp 5)
        progress.box_level = min(progress.box_level + 1, 5)
        if progress.box_level >= 5:
            progress.status = FlashcardStatusEnum.MASTERED
        else:
            progress.status = FlashcardStatusEnum.LEARNING
    else:
        # Nếu quên: reset về hộp 1 để học lại
        progress.box_level = 1
        progress.status = FlashcardStatusEnum.LEARNING

    # Tính thời điểm ôn tập tiếp theo
    interval = BOX_INTERVALS.get(progress.box_level, timedelta(days=1))
    progress.next_review_at = now + interval

    db.commit()
    db.refresh(progress)
    return progress

def toggle_card_reminder(db: Session, user_id: int, flashcard_id: int, enable: Optional[bool] = None) -> UserFlashcardProgress:
    """Bật hoặc tắt lịch nhắc ôn lại cho một thẻ Flashcard"""
    now = datetime.utcnow()
    progress = db.query(UserFlashcardProgress).filter(
        UserFlashcardProgress.user_id == user_id,
        UserFlashcardProgress.flashcard_id == flashcard_id
    ).first()

    if not progress:
        progress = UserFlashcardProgress(
            user_id=user_id,
            flashcard_id=flashcard_id,
            box_level=1,
            review_count=0,
            status=FlashcardStatusEnum.LEARNING
        )
        db.add(progress)

    curr_status = progress.status.value if hasattr(progress.status, "value") else str(progress.status)
    is_currently_reminded = bool(progress.next_review_at and curr_status == "LEARNING")
    should_enable = (not is_currently_reminded) if enable is None else enable

    if should_enable:
        progress.status = FlashcardStatusEnum.LEARNING
        progress.box_level = 1
        progress.next_review_at = now + timedelta(days=1)
    else:
        progress.next_review_at = None

    db.commit()
    db.refresh(progress)
    return progress

def mark_card_mastered(db: Session, user_id: int, flashcard_id: int) -> UserFlashcardProgress:
    """Đánh dấu thẻ đã thuộc mà không làm mất thẻ khỏi danh sách hiển thị"""
    now = datetime.utcnow()
    progress = db.query(UserFlashcardProgress).filter(
        UserFlashcardProgress.user_id == user_id,
        UserFlashcardProgress.flashcard_id == flashcard_id
    ).first()

    if not progress:
        progress = UserFlashcardProgress(
            user_id=user_id,
            flashcard_id=flashcard_id,
            box_level=5,
            review_count=1,
            status=FlashcardStatusEnum.MASTERED,
            last_reviewed_at=now,
            next_review_at=now + timedelta(days=30)
        )
        db.add(progress)
    else:
        progress.status = FlashcardStatusEnum.MASTERED
        progress.box_level = 5
        progress.review_count += 1
        progress.last_reviewed_at = now
        progress.next_review_at = now + timedelta(days=30)

    db.commit()
    db.refresh(progress)
    return progress


