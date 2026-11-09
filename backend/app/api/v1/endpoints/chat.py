import time
import uuid
import json
import logging
import asyncio
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import settings
from app.models.user import User
from app.models.chat import Conversation, ChatMessage
from app.schemas.chat import (
    ScenarioItem,
    CustomScenarioGenerateRequest,
    ConversationStartRequest,
    ConversationResponse,
    ConversationDetailResponse,
    ChatMessageSendRequest,
    ChatMessageResponse,
    ChatVoiceTurnResponse,
    LiveKitTokenRequest,
    LiveKitTokenResponse,
    BatchMessagesRequest
)
from app.services import auth_service, chat_service
from livekit.api import AccessToken, VideoGrants, LiveKitAPI, CreateAgentDispatchRequest

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/scenarios", response_model=List[ScenarioItem], summary="Lấy danh sách các kịch bản đóng vai (Scenarios)")
def list_scenarios():
    """Lấy danh sách kịch bản như Phỏng vấn, Đặt phòng khách sạn, Gọi món nhà hàng..."""
    return chat_service.get_all_scenarios()

@router.post("/scenarios", response_model=ScenarioItem, status_code=status.HTTP_201_CREATED, summary="Tạo kịch bản đóng vai mới (Lưu vào danh sách)")
def create_scenario(scenario: ScenarioItem):
    """Thêm kịch bản đóng vai mới vào danh sách hệ thống"""
    return chat_service.add_custom_scenario(scenario)

@router.post("/scenarios/generate", response_model=ScenarioItem, status_code=status.HTTP_201_CREATED, summary="AI tự động tạo kịch bản đóng vai từ chủ đề người dùng yêu cầu")
def generate_scenario(req: CustomScenarioGenerateRequest):
    """Tự động sinh tiêu đề, vai trò nhân vật và câu mở đầu theo bất kỳ chủ đề tự do nào bằng AI"""
    return chat_service.generate_custom_scenario(req.topic)

@router.post("/conversations", response_model=ConversationDetailResponse, status_code=status.HTTP_201_CREATED, summary="Bắt đầu phiên hội thoại đóng vai mới (Kèm giọng nói mở đầu của Bot)")
@router.post("/start", response_model=ConversationDetailResponse, status_code=status.HTTP_201_CREATED, summary="Bắt đầu phiên hội thoại đóng vai mới (Alias)")
def create_conversation(

    req: ConversationStartRequest,
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    user_id = current_user.id if current_user else 1
    conv = chat_service.start_conversation(
        db=db,
        user_id=user_id,
        scenario_id=req.scenario_id,
        custom_topic=req.custom_topic
    )
    messages = db.query(ChatMessage).filter(ChatMessage.conversation_id == conv.id).all()

    return ConversationDetailResponse(
        id=conv.id,
        user_id=conv.user_id,
        scenario_title=conv.scenario_title,
        fluency_score=conv.fluency_score,
        created_at=conv.created_at,
        messages=[chat_service.to_chat_message_response(m) for m in messages]
    )

@router.get("/conversations", response_model=List[ConversationResponse], summary="Danh sách các phiên hội thoại của học viên")
def get_conversations(
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    user_id = current_user.id if current_user else 1
    convs = db.query(Conversation).filter(
        Conversation.user_id == user_id
    ).order_by(Conversation.created_at.desc()).limit(20).all()
    return convs

@router.get("/conversations/{id}", response_model=ConversationDetailResponse, summary="Chi tiết phiên hội thoại và tin nhắn")
def get_conversation_detail(
    id: int,
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    user_id = current_user.id if current_user else 1
    conv = db.query(Conversation).filter(
        Conversation.id == id,
        Conversation.user_id == user_id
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
        messages=[chat_service.to_chat_message_response(m) for m in messages]
    )

@router.post("/conversations/{id}/messages", response_model=ChatMessageResponse, summary="Gửi tin nhắn văn bản & nhận phản hồi âm thanh từ AI Bot")
def send_message(
    id: int,
    req: ChatMessageSendRequest,
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Gửi tin nhắn văn bản: Bot Gemini sẽ trả lời tự nhiên kèm file giọng nói phát âm chuẩn bản xứ (`audio_url`).
    """
    if not req.message_text.strip():
        raise HTTPException(status_code=400, detail="Tin nhắn không được để trống.")

    user_id = current_user.id if current_user else 1
    bot_reply = chat_service.send_chat_message(
        db=db,
        conversation_id=id,
        user_id=user_id,
        message_text=req.message_text,
        audio_url=req.audio_url
    )
    if not bot_reply:
        raise HTTPException(status_code=404, detail="Phiên hội thoại không tồn tại hoặc không thuộc về bạn.")

    return bot_reply

@router.post("/conversations/{id}/voice", response_model=ChatVoiceTurnResponse, summary="Gửi ghi âm giọng nói & nhận phản hồi âm thanh từ Bot (Voice-to-Voice)")
async def send_voice_message(
    id: int,
    audio_file: UploadFile = File(..., description="File ghi âm giọng nói của bạn (.wav, .mp3, .m4a, .webm)"),
    transcribed_text: Optional[str] = Form(None, description="Văn bản nhận diện giọng nói từ client (nếu có để xử lý siêu tốc)"),
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Hội thoại giọng nói trực tiếp 2 chiều với AI (Voice-to-Voice):
    1. Người dùng gửi file ghi âm tiếng Anh
    2. Whisper ASR tự động chuyển giọng nói thành văn bản (hoặc dùng text nhận diện trực tiếp từ browser)
    3. Gemini Bot phân tích ngữ cảnh và trả lời tự nhiên
    4. Edge Neural TTS tự động chuyển câu trả lời thành giọng đọc bản xứ chuẩn
    5. Trả về văn bản và link file âm thanh của cả 2 bên
    """
    user_id = current_user.id if current_user else 1
    audio_bytes = await audio_file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="File ghi âm không có nội dung.")

    turn_result = chat_service.send_chat_voice_message(
        db=db,
        conversation_id=id,
        user_id=user_id,
        audio_bytes=audio_bytes,
        original_filename=audio_file.filename or "recording.wav",
        transcribed_text=transcribed_text
    )
    if not turn_result:
        raise HTTPException(status_code=404, detail="Phiên hội thoại không tồn tại hoặc không thuộc về bạn.")

    return turn_result


@router.post("/livekit/token", response_model=LiveKitTokenResponse, summary="Tạo WebRTC token và dispatch Emma AI agent vào LiveKit room")
async def get_livekit_token(
    req: LiveKitTokenRequest,
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Cung cấp token WebRTC LiveKit kết nối trực tiếp đến Gemini Multimodal Live:
    - Độ trễ siêu tốc dưới 300ms
    - Nói chen ngang ngắt lời tự nhiên (Full Duplex)
    - Nhận diện giọng nói và phát âm thời gian thực
    """
    user_id = current_user.id if current_user else 1
    
    # Kiểm tra hoặc tạo mới phiên hội thoại
    conv = None
    if req.conversation_id:
        conv = db.query(Conversation).filter(
            Conversation.id == req.conversation_id,
            Conversation.user_id == user_id
        ).first()

    if not conv:
        conv = chat_service.start_conversation(
            db=db,
            user_id=user_id,
            scenario_id=req.scenario_id or "custom",
            custom_topic=req.custom_topic
        )

    room_name = f"call_{conv.id}_{int(time.time())}"
    participant_identity = f"learner_{user_id}_{uuid.uuid4().hex[:6]}"
    
    token = (
        AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
        .with_identity(participant_identity)
        .with_name(getattr(current_user, "full_name", f"User {user_id}") or f"User {user_id}")
        .with_grants(VideoGrants(room_join=True, room=room_name, can_publish=True, can_subscribe=True))
        .to_jwt()
    )

    # Dispatch agent Emma vào phòng ngầm song song (không chặn trả về token cho client)
    metadata = json.dumps({
        "conversation_id": conv.id,
        "topic": req.custom_topic or conv.scenario_title,
        "scenario": conv.scenario_title
    })

    async def _dispatch_agent():
        try:
            async with LiveKitAPI(settings.LIVEKIT_URL, settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET) as api:
                await api.agent_dispatch.create_dispatch(
                    CreateAgentDispatchRequest(
                        agent_name="emma-tutor",
                        room=room_name,
                        metadata=metadata
                    )
                )
        except Exception as e:
            logger.warning(f"LiveKit agent dispatch notification: {e}")

    asyncio.create_task(_dispatch_agent())

    return LiveKitTokenResponse(
        server_url=settings.LIVEKIT_URL,
        room_name=room_name,
        token=token,
        participant_identity=participant_identity,
        conversation_id=conv.id
    )


@router.post("/conversations/{id}/batch_messages", response_model=List[ChatMessageResponse], summary="Lưu hàng loạt tin nhắn sau cuộc gọi LiveKit vào lịch sử")
def save_batch_messages(
    id: int,
    req: BatchMessagesRequest,
    current_user: Optional[User] = Depends(auth_service.get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Sau khi kết thúc cuộc gọi giọng nói thời gian thực (nhấn nút X),
    toàn bộ các câu hội thoại diễn ra sẽ được lưu lại vào lịch sử dạng text
    để người dùng xem lại trực tiếp trên giao diện chat.
    """
    user_id = current_user.id if current_user else 1
    conv = db.query(Conversation).filter(
        Conversation.id == id,
        Conversation.user_id == user_id
    ).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Phiên hội thoại không tồn tại.")

    saved_messages = []
    for item in req.messages:
        if not item.text or not item.text.strip():
            continue
        msg = ChatMessage(
            conversation_id=conv.id,
            sender="bot" if item.sender == "bot" else "user",
            message_text=item.text.strip()
        )
        db.add(msg)
        saved_messages.append(msg)
    
    db.commit()
    for msg in saved_messages:
        db.refresh(msg)

    return [chat_service.to_chat_message_response(m) for m in saved_messages]

