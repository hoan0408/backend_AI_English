from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel

class WritingSubmitRequest(BaseModel):
    original_text: Optional[str] = None
    content: Optional[str] = None  # Alias tiện dụng cho Swagger UI / Frontend
    lesson_id: Optional[int] = None


class WritingErrorDetail(BaseModel):
    error_type: str  # Grammar, Spelling, Punctuation, Vocabulary, Style
    original_fragment: str
    corrected_fragment: str
    explanation: str

class WritingResultResponse(BaseModel):
    id: int
    user_id: int
    lesson_id: Optional[int] = None
    original_text: str
    corrected_text: str
    overall_score: int
    estimated_band: str
    errors: List[WritingErrorDetail] = []
    vocabulary_suggestions: List[str] = []
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

