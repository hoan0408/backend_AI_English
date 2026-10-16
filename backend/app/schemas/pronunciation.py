from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel
from app.models.practice import PronunciationStatusEnum

class PhonemeResult(BaseModel):
    char: str
    score: float
    status: str  # "CORRECT", "WEAK", "INCORRECT"

class PronunciationWordResult(BaseModel):
    word: str
    target_ipa: Optional[str] = None
    user_ipa: Optional[str] = None
    score: Optional[float] = None
    status: PronunciationStatusEnum
    color: str  # "#22c55e" (Green), "#ef4444" (Red), "#f59e0b" (Yellow)
    error_type: Optional[str] = None
    audio_native_url: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    phonemes: Optional[List[PhonemeResult]] = None

class PronunciationAnalysisResponse(BaseModel):
    session_id: int
    user_id: int
    lesson_id: Optional[int] = None
    target_text: str
    transcribed_text: str
    audio_user_url: Optional[str] = None
    overall_score: float
    average_pitch: float
    ai_feedback: Optional[str] = None
    word_analysis: List[PronunciationWordResult]

class PracticeSessionResponse(BaseModel):
    id: int
    user_id: int
    lesson_id: Optional[int] = None
    target_text: str
    audio_user_url: Optional[str] = None
    overall_score: float
    average_pitch: float
    ai_feedback: Optional[str] = None
    created_at: Optional[datetime] = None
    pronunciation_results: List[PronunciationWordResult] = []

    class Config:
        from_attributes = True

