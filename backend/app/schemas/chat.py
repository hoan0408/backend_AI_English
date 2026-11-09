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

class ChatMessageFeedback(BaseModel):
    needs_improvement: bool = False
    original_phrase: str = ""
    recommended_phrase: str = ""
    explanation: str = ""

class ChatMessageResponse(BaseModel):
    id: int
    conversation_id: int
    sender: ChatSenderEnum
    message_text: str
    audio_url: Optional[str] = None
    feedback_json: Optional[str] = None
    feedback: Optional[ChatMessageFeedback] = None
    translation_vi: Optional[str] = None
    suggested_answer: Optional[str] = None
    user_feedback: Optional[ChatMessageFeedback] = None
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

class LiveKitTokenRequest(BaseModel):
    conversation_id: Optional[int] = None
    scenario_id: Optional[str] = "custom"
    custom_topic: Optional[str] = None

class LiveKitTokenResponse(BaseModel):
    server_url: str
    room_name: str
    token: str
    participant_identity: str
    conversation_id: int

class BatchMessageItem(BaseModel):
    sender: str
    text: str

class BatchMessagesRequest(BaseModel):
    messages: List[BatchMessageItem]


