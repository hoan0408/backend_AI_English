from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel
from app.models.chat import ChatSenderEnum

class ScenarioItem(BaseModel):
    id: str
    title: str
    description: str
    bot_role: str
    user_role: str
    starter_message: str
    category: Optional[str] = "daily"

class CustomScenarioGenerateRequest(BaseModel):
    topic: str

class ConversationStartRequest(BaseModel):
    scenario_id: Optional[str] = "custom"
    custom_topic: Optional[str] = None  # Chủ đề bất kỳ do người dùng tự nhập (ví dụ: "Mua vé xem phim", "Gọi đồ ở Starbucks")

class ChatMessageSendRequest(BaseModel):
    message_text: str
    audio_url: Optional[str] = None

class ChatMessageResponse(BaseModel):
    id: int
    conversation_id: int
    sender: ChatSenderEnum
    message_text: str
    audio_url: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class ConversationResponse(BaseModel):
    id: int
    user_id: int
    scenario_title: str
    fluency_score: float
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class ConversationDetailResponse(ConversationResponse):
    messages: List[ChatMessageResponse] = []

class ChatVoiceTurnResponse(BaseModel):
    conversation_id: int
    user_message: ChatMessageResponse
    bot_message: ChatMessageResponse
    fluency_score: float

