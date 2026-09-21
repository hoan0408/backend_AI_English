from datetime import datetime, timedelta
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_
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

def add_card_to_deck(db: Session, deck_id: int, card_in: FlashcardCreate) -> Flashcard:
    card = Flashcard(
        deck_id=deck_id,
        word=card_in.word,
        ipa=card_in.ipa,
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

def get_cards_to_review(db: Session, user_id: int, deck_id: Optional[int] = None) -> List[Flashcard]:
    """Lấy các thẻ đến hạn cần ôn tập (Spaced Repetition) hoặc thẻ mới chưa học"""
    now = datetime.utcnow()
    query = db.query(Flashcard)
    if deck_id:
        query = query.filter(Flashcard.deck_id == deck_id)
        
    all_cards = query.all()
    review_cards = []
    
    for card in all_cards:
        progress = db.query(UserFlashcardProgress).filter(
            UserFlashcardProgress.user_id == user_id,
            UserFlashcardProgress.flashcard_id == card.id
        ).first()
        
        # Nếu chưa từng học (thẻ mới) hoặc đã đến thời điểm next_review_at
        if not progress or not progress.next_review_at or progress.next_review_at <= now:
            review_cards.append(card)
            
    return review_cards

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

