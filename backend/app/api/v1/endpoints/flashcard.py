from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.user import User
from app.models.flashcard import FlashcardDeck, Flashcard
from sqlalchemy import func
from app.schemas.flashcard import (
    FlashcardDeckResponse,
    FlashcardDeckDetailResponse,
    FlashcardDeckCreate,
    FlashcardResponse,
    FlashcardCreate,
    FlashcardNoteRequest,
    FlashcardNoteResponse,
    FlashcardReviewRequest,
    UserFlashcardProgressResponse,
    FlashcardRemindersResponse
)
from app.services import auth_service, flashcard_service

router = APIRouter()

@router.get("/reminders", response_model=FlashcardRemindersResponse, summary="Lấy danh sách từ vựng cần ôn tập hôm nay và ngày mai")
def get_flashcard_reminders(
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    return flashcard_service.get_flashcard_reminders(db, current_user.id)

@router.get("/cards", response_model=List[FlashcardResponse], summary="Xem flashcard, từ đã note, hoặc từ cần ôn hôm nay")
def list_flashcards(
    deck_id: Optional[int] = Query(None, gt=0),
    noted_only: bool = Query(False),
    due_only: bool = Query(False),
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    return flashcard_service.get_flashcards(db, current_user.id, deck_id, noted_only, due_only)


@router.put("/cards/{card_id}/note", response_model=FlashcardNoteResponse, summary="Tick hoặc bỏ tick một từ")
def set_flashcard_note(
    card_id: int,
    payload: FlashcardNoteRequest,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    try:
        return flashcard_service.set_flashcard_note(db, current_user.id, card_id, payload.is_noted)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

@router.post("/saved", response_model=FlashcardResponse, summary="Lưu từ vào bộ thẻ cá nhân")
def save_word(card_in: FlashcardCreate, current_user: User = Depends(auth_service.get_current_user), db: Session = Depends(get_db)):
    word = card_in.word.strip()
    meaning = card_in.meaning.strip()
    if not word or not meaning or len(word) > 100:
        raise HTTPException(status_code=400, detail="Nhập từ (tối đa 100 ký tự) và nghĩa cần ghi nhớ.")
    deck = db.query(FlashcardDeck).filter(
        FlashcardDeck.user_id == current_user.id,
        FlashcardDeck.title == "Từ đã lưu", FlashcardDeck.is_public == False
    ).first()
    if not deck:
        deck = flashcard_service.create_deck(db, current_user.id, FlashcardDeckCreate(title="Từ đã lưu", is_public=False))
    existing = db.query(Flashcard).filter(Flashcard.deck_id == deck.id, func.lower(Flashcard.word) == word.lower()).first()
    if existing:
        if not existing.ipa:
            existing.ipa = flashcard_service.resolve_ipa(db, word, card_in.ipa)
            db.commit()
            db.refresh(existing)
        return existing
    return flashcard_service.add_card_to_deck(db, deck.id, card_in.model_copy(update={"word": word, "meaning": meaning}))

@router.get("/decks", response_model=List[FlashcardDeckResponse], summary="Lấy danh sách các bộ thẻ Flashcard")
def list_decks(
    lesson_id: Optional[int] = Query(None, description="Lọc bộ thẻ theo bài học"),
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    user_id = current_user.id if current_user else None
    return flashcard_service.get_decks(db, user_id=user_id, lesson_id=lesson_id)

@router.post("/decks", response_model=FlashcardDeckResponse, status_code=status.HTTP_201_CREATED, summary="Tạo bộ thẻ Flashcard mới")
def create_deck(
    deck_in: FlashcardDeckCreate,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    return flashcard_service.create_deck(db, user_id=current_user.id, deck_in=deck_in)

@router.get("/decks/{deck_id}", response_model=FlashcardDeckDetailResponse, summary="Xem chi tiết bộ thẻ kèm các thẻ từ vựng")
def get_deck_detail(
    deck_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional)
):
    deck = flashcard_service.get_deck_by_id(db, deck_id)
    if not deck or (not deck.is_public and (not current_user or deck.user_id != current_user.id)):
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ thẻ Flashcard.")
    return deck

@router.post("/decks/{deck_id}/cards", response_model=FlashcardResponse, status_code=status.HTTP_201_CREATED, summary="Thêm thẻ từ vựng vào bộ thẻ")
def add_card(
    deck_id: int,
    card_in: FlashcardCreate,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    deck = flashcard_service.get_deck_by_id(db, deck_id)
    if not deck or deck.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ thẻ Flashcard.")
    return flashcard_service.add_card_to_deck(db, deck_id=deck_id, card_in=card_in)

@router.get("/review", response_model=List[FlashcardResponse], summary="Lấy thẻ mới và thẻ đến hạn ôn")
def get_cards_for_review(
    deck_id: Optional[int] = Query(None, description="Lọc theo bộ thẻ cụ thể"),
    all_cards: bool = Query(False, description="True để duyệt tất cả thẻ; False để ôn thẻ mới và thẻ đến hạn"),
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    """
    Mặc định lấy thẻ mới và thẻ đến hạn ôn tập (Spaced Repetition).
    Dùng all_cards=True để duyệt toàn bộ bộ thẻ mà không thay đổi lịch ôn.
    """
    user_id = current_user.id
    return flashcard_service.get_cards_to_review(db, user_id=user_id, deck_id=deck_id, all_cards=all_cards)

@router.post("/cards/{card_id}/reminder", response_model=UserFlashcardProgressResponse, summary="Đặt hoặc hủy lịch nhắc ôn lại cho thẻ Flashcard")
def toggle_card_reminder(
    card_id: int,
    enable: Optional[bool] = Query(None, description="Bật/tắt nhắc ôn. Nếu None sẽ đảo trạng thái"),
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    user_id = current_user.id
    card = db.get(Flashcard, card_id)
    deck = db.get(FlashcardDeck, card.deck_id) if card else None
    if not deck or (not deck.is_public and deck.user_id != user_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy thẻ Flashcard.")
    return flashcard_service.toggle_card_reminder(db, user_id=user_id, flashcard_id=card_id, enable=enable)

@router.post("/cards/{card_id}/review", response_model=UserFlashcardProgressResponse, summary="Ghi nhận kết quả ôn tập một thẻ (Nhớ / Quên)")
def submit_card_review(
    card_id: int,
    review_in: FlashcardReviewRequest,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    """
    - Nhớ (True): Thăng cấp hộp ghi nhớ (1 -> 5), kéo dài chu kỳ ôn tập tiếp theo.
    - Quên (False): Reset về hộp 1 để học lại vào ngày mai.
    """
    user_id = current_user.id
    card = db.get(Flashcard, card_id)
    deck = db.get(FlashcardDeck, card.deck_id) if card else None
    if not deck or (not deck.is_public and deck.user_id != user_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy thẻ ôn tập.")
    return flashcard_service.review_card(
        db,
        user_id=user_id,
        flashcard_id=card_id,
        is_remembered=review_in.is_remembered
    )

