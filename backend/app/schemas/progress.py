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

class QuizStats(BaseModel):
    total_attempts: int = 0
    average_score: float = 0.0
    passed_count: int = 0

class FlashcardStats(BaseModel):
    total_cards_learned: int = 0
    mastered_count: int = 0
    learning_count: int = 0
    total_reviews: int = 0

class RecentActivity(BaseModel):
    type: str  # SPEAKING, WRITING, CHAT, QUIZ, FLASHCARD
    title: str
    score: Optional[float] = None
    created_at: Optional[datetime] = None

class WeeklyDayActivity(BaseModel):
    day: str  # "T2", "T3", "T4", "T5", "T6", "T7", "CN"
    day_name: str  # "Thứ 2", "Thứ 3", etc.
    date: str  # "YYYY-MM-DD"
    studied: bool
    is_today: bool
    is_future: bool

class UserProgressDashboardResponse(BaseModel):
    user_id: int
    full_name: str
    target_level: str
    streak: int = 0
    longest_streak: int = 0
    today_studied: bool = False
    weekly_activity: List[WeeklyDayActivity] = []
    speaking: SpeakingStats
    writing: WritingStats
    chat: ChatStats
    quiz: Optional[QuizStats] = None
    flashcard: Optional[FlashcardStats] = None
    total_sessions: int = 0
    recent_activities: List[RecentActivity] = []

