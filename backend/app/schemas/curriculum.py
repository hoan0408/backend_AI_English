from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel
from app.models.curriculum import TopicLevelEnum, LessonTypeEnum

# --- LESSON CONTENT SCHEMAS ---
class LessonContentBase(BaseModel):
    target_text: str
    task_guidance: Optional[str] = None
    sample_text: Optional[str] = None
    ipa_guide: Optional[str] = None
    hint_translation: Optional[str] = None
    audio_url: Optional[str] = None

class LessonContentCreate(LessonContentBase):
    pass

class LessonContentResponse(LessonContentBase):
    id: int
    lesson_id: int

    class Config:
        from_attributes = True

# --- LESSON SCHEMAS ---
class LessonBase(BaseModel):
    title: str
    type: LessonTypeEnum
    order_index: int = 1

class LessonCreate(LessonBase):
    topic_id: int

class LessonResponse(LessonBase):
    id: int
    topic_id: int
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class LessonDetailResponse(LessonResponse):
    contents: List[LessonContentResponse] = []

# --- TOPIC SCHEMAS ---
class TopicBase(BaseModel):
    title: str
    level: TopicLevelEnum
    description: Optional[str] = None
    icon_url: Optional[str] = None

class TopicCreate(TopicBase):
    pass

class TopicResponse(TopicBase):
    id: int
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class TopicDetailResponse(TopicResponse):
    lessons: List[LessonResponse] = []

