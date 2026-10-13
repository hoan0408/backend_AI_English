from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class WritingSubmitRequest(BaseModel):
    original_text: Optional[str] = Field(None, max_length=10000)
    content: Optional[str] = Field(None, max_length=10000)
    lesson_id: Optional[int] = Field(None, gt=0)
    prompt: Optional[str] = Field(None, max_length=10000)

class WritingErrorDetail(BaseModel):
    error_type: str  # Grammar, Spelling, Punctuation, Vocabulary, Style
    original_fragment: str
    corrected_fragment: str
    explanation: str

class WritingEvaluationData(BaseModel):
    overall_score: Optional[int] = Field(None, ge=0, le=100)
    estimated_band: Optional[str] = Field(None, max_length=20)
    corrected_text: str = Field(min_length=1)
    errors: List[WritingErrorDetail] = []
    vocabulary_suggestions: List[str] = []
    task_feedback: Optional[str] = None


class WritingResultResponse(BaseModel):
    id: int
    user_id: int
    lesson_id: Optional[int] = None
    original_text: str
    corrected_text: str
    overall_score: Optional[int] = None
    estimated_band: Optional[str] = None
    task_type: str = 'unknown'
    assessment_method: str = 'unknown'
    task_feedback: Optional[str] = None
    errors: List[WritingErrorDetail] = []
    vocabulary_suggestions: List[str] = []
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

