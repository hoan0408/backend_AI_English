from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.user import User
from app.schemas.flashcard import (
    FlashcardDeckResponse,
    FlashcardDeckDetailResponse,
    FlashcardDeckCreate,
    FlashcardResponse,
    FlashcardCreate,
    FlashcardReviewRequest,
    UserFlashcardProgressResponse
)
from app.services import auth_service, flashcard_service

router = APIRouter()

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
    db: Session = Depends(get_db)
):
    deck = flashcard_service.get_deck_by_id(db, deck_id)
    if not deck:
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
    if not deck:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ thẻ Flashcard.")
    return flashcard_service.add_card_to_deck(db, deck_id=deck_id, card_in=card_in)

@router.get("/review", response_model=List[FlashcardResponse], summary="Lấy danh sách thẻ cần ôn tập hôm nay (Spaced Repetition)")
def get_cards_for_review(
    deck_id: Optional[int] = Query(None, description="Lọc theo bộ thẻ cụ thể"),
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Áp dụng thuật toán Spaced Repetition (SRS Leitner Box):
    Chỉ trả về các thẻ chưa học hoặc các thẻ đã đến thời điểm cần ôn tập lại.
    """
    user_id = current_user.id if current_user else 1
    return flashcard_service.get_cards_to_review(db, user_id=user_id, deck_id=deck_id)

@router.post("/cards/{card_id}/review", response_model=UserFlashcardProgressResponse, summary="Ghi nhận kết quả ôn tập một thẻ (Nhớ / Quên)")
def submit_card_review(
    card_id: int,
    review_in: FlashcardReviewRequest,
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    - Nhớ (True): Thăng cấp hộp ghi nhớ (1 -> 5), kéo dài chu kỳ ôn tập tiếp theo.
    - Quên (False): Reset về hộp 1 để học lại vào ngày mai.
    """
    user_id = current_user.id if current_user else 1
    return flashcard_service.review_card(
        db,
        user_id=user_id,
        flashcard_id=card_id,
        is_remembered=review_in.is_remembered
    )

