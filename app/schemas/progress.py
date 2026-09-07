from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel

class SpeakingStats(BaseModel):
    total_sessions: int
    average_score: float
    average_pitch: float

class WritingStats(BaseModel):
    total_essays: int
    average_score: float
    estimated_band: str

class ChatStats(BaseModel):
    total_conversations: int
    total_messages: int
    average_fluency: float

class RecentActivity(BaseModel):
    type: str  # SPEAKING, WRITING, CHAT
    title: str
    score: Optional[float] = None
    created_at: Optional[datetime] = None

class UserProgressDashboardResponse(BaseModel):
    user_id: int
    full_name: str
    target_level: str
    speaking: SpeakingStats
    writing: WritingStats
    chat: ChatStats
    recent_activities: List[RecentActivity] = []

