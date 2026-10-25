from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.user import User
from app.schemas.dictionary import (
    DictionaryWordResponse,
    DictionaryWordCreate,
    SearchHistoryResponse
)
from app.services import auth_service, dictionary_service

router = APIRouter()

@router.get("/search", response_model=List[DictionaryWordResponse], summary="Tra cứu từ điển tiếng Anh - Việt")
def search_dictionary(
    q: str = Query(..., min_length=1, description="Từ tiếng Anh hoặc nghĩa tiếng Việt cần tra cứu"),
    auto_ai: bool = Query(False, description="Nếu từ chưa có trong DB, tự động dùng Gemini AI phân tích và lưu từ mới"),
    raw: bool = Query(False, description="Nếu bật raw=true, tìm kiếm trực tiếp không tự động sửa lỗi chính tả"),
    record_history: bool = Query(False, description="Chỉ ghi nhận lịch sử khi người dùng nhấn tìm kiếm chính thức hoặc chọn từ"),
    limit: int = Query(20, ge=1, le=100),
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Tra cứu từ vựng theo từ tiếng Anh hoặc nghĩa tiếng Việt.
    Nếu bật `auto_ai=true` và từ chưa có, AI Gemini sẽ tự động định nghĩa từ và lưu vào CSDL.
    Tự động nhận diện lỗi chính tả (spell-correction) và trả về từ gợi ý kèm cờ suggested_correction.
    """
    clean_q = q.strip()
    suggestion = None
    if not raw:
        suggestion = dictionary_service.check_spelling_suggestion(db, clean_q)

    search_kw = suggestion if suggestion else clean_q
    words = dictionary_service.search_words(db, keyword=search_kw, limit=limit)

    if not words and auto_ai:
        ai_word = dictionary_service.ai_lookup_and_create_word(db, word=search_kw)
        if ai_word:
            words = [dictionary_service.word_to_dict(ai_word)]

    # Nếu có gợi ý sửa lỗi chính tả và từ gợi ý khác với từ người dùng gõ
    if suggestion and words and suggestion.strip().lower() != clean_q.strip().lower():
        for w in words:
            if isinstance(w, dict):
                w["suggested_correction"] = suggestion
                w["original_query"] = clean_q
            else:
                setattr(w, "suggested_correction", suggestion)
                setattr(w, "original_query", clean_q)

    # Chỉ ghi nhận lịch sử khi record_history=True (tìm kiếm chính thức hoặc click chọn từ)
    if record_history and current_user and words:
        first_id = words[0]["id"] if isinstance(words[0], dict) else words[0].id
        dictionary_service.record_search_history(db, user_id=current_user.id, word_id=first_id)

    return words

@router.get("/ai-lookup", response_model=DictionaryWordResponse, summary="Tra từ điển thông minh bằng AI Gemini (tự động phân tích & lưu từ)")
def ai_lookup_word(
    word: str = Query(..., min_length=1, description="Từ tiếng Anh cần tra cứu"),
    raw: bool = Query(False, description="Nếu bật raw=true, không tự động sửa lỗi chính tả"),
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Tra từ thông minh: nếu từ đã có trong CSDL sẽ trả về ngay.
    Nếu chưa có, AI Gemini sẽ tự động tra cứu, phiên âm IPA, dịch nghĩa tiếng Việt, sinh ví dụ thực tế và lưu vào hệ thống.
    """
    clean_word = word.strip()
    suggestion = None
    if not raw:
        suggestion = dictionary_service.check_spelling_suggestion(db, clean_word)

    lookup_target = suggestion if suggestion else clean_word
    result = dictionary_service.ai_lookup_and_create_word(db, word=lookup_target)
    if not result:
        raise HTTPException(status_code=404, detail="Không thể phân tích từ vựng này qua AI. Vui lòng kiểm tra lại từ khóa.")

    dict_res = dictionary_service.word_to_dict(result)
    if suggestion:
        dict_res["suggested_correction"] = suggestion
        dict_res["original_query"] = clean_word

    if current_user:
        dictionary_service.record_search_history(db, user_id=current_user.id, word_id=dict_res["id"])
    return dict_res

@router.get("/words/{word_id}", response_model=DictionaryWordResponse, summary="Xem chi tiết một từ trong từ điển")
def get_word_detail(
    word_id: int,
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    word = dictionary_service.get_word_by_id(db, word_id)
    if not word:
        raise HTTPException(status_code=404, detail="Không tìm thấy từ trong từ điển.")
    if current_user:
        dictionary_service.record_search_history(db, user_id=current_user.id, word_id=word.id)
    return word

@router.post("/words", response_model=DictionaryWordResponse, status_code=status.HTTP_201_CREATED, summary="Thêm từ mới vào từ điển")
def add_word_to_dictionary(
    word_in: DictionaryWordCreate,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    existing = dictionary_service.get_word_by_text(db, word_in.word)
    if existing:
        raise HTTPException(status_code=400, detail="Từ vựng này đã tồn tại trong từ điển.")
    return dictionary_service.create_word(db, word_in)

@router.get("/history", response_model=List[SearchHistoryResponse], summary="Xem lịch sử tra cứu của học viên")
def get_my_search_history(
    limit: int = Query(15, ge=1, le=50),
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    user_id = current_user.id if current_user else 1
    return dictionary_service.get_user_search_history(db, user_id=user_id, limit=limit)

