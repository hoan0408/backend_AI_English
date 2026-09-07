from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.user import User
from app.models.chat import Conversation, ChatMessage
from app.schemas.chat import (
    ScenarioItem,
    ConversationStartRequest,
    ConversationResponse,
    ConversationDetailResponse,
    ChatMessageSendRequest,
    ChatMessageResponse
)
from app.services import auth_service, chat_service

router = APIRouter()

@router.get("/scenarios", response_model=List[ScenarioItem], summary="Lấy danh sách các kịch bản đóng vai (Scenarios)")
def list_scenarios():
    """Lấy danh sách kịch bản như Phỏng vấn, Đặt phòng khách sạn, Gọi món nhà hàng..."""
    return chat_service.get_all_scenarios()

@router.post("/conversations", response_model=ConversationDetailResponse, status_code=status.HTTP_201_CREATED, summary="Bắt đầu phiên hội thoại đóng vai mới")
def create_conversation(
    req: ConversationStartRequest,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    conv = chat_service.start_conversation(db, current_user.id, req.scenario_id)
    messages = db.query(ChatMessage).filter(ChatMessage.conversation_id == conv.id).all()
    
    return ConversationDetailResponse(
        id=conv.id,
        user_id=conv.user_id,
        scenario_title=conv.scenario_title,
        fluency_score=conv.fluency_score,
        created_at=conv.created_at,
        messages=[ChatMessageResponse.model_validate(m) for m in messages]
    )

@router.get("/conversations", response_model=List[ConversationResponse], summary="Danh sách các phiên hội thoại của học viên")
def get_conversations(
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    convs = db.query(Conversation).filter(
        Conversation.user_id == current_user.id
    ).order_by(Conversation.created_at.desc()).limit(20).all()
    return convs

@router.get("/conversations/{id}", response_model=ConversationDetailResponse, summary="Chi tiết phiên hội thoại và tin nhắn")
def get_conversation_detail(
    id: int,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    conv = db.query(Conversation).filter(
        Conversation.id == id,
        Conversation.user_id == current_user.id
    ).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên hội thoại.")

    messages = db.query(ChatMessage).filter(
        ChatMessage.conversation_id == conv.id
    ).order_by(ChatMessage.created_at.asc()).all()

    return ConversationDetailResponse(
        id=conv.id,
        user_id=conv.user_id,
        scenario_title=conv.scenario_title,
        fluency_score=conv.fluency_score,
        created_at=conv.created_at,
        messages=[ChatMessageResponse.model_validate(m) for m in messages]
    )

@router.post("/conversations/{id}/messages", response_model=ChatMessageResponse, summary="Gửi tin nhắn & nhận phản hồi từ AI Bot")
def send_message(
    id: int,
    req: ChatMessageSendRequest,
    current_user: User = Depends(auth_service.get_current_user),
    db: Session = Depends(get_db)
):
    if not req.message_text.strip():
        raise HTTPException(status_code=400, detail="Tin nhắn không được để trống.")
        
    bot_reply = chat_service.send_chat_message(
        db=db,
        conversation_id=id,
        user_id=current_user.id,
        message_text=req.message_text,
        audio_url=req.audio_url
    )
    if not bot_reply:
        raise HTTPException(status_code=404, detail="Phiên hội thoại không tồn tại hoặc không thuộc về bạn.")
        
    return bot_reply

