from typing import Literal
from pydantic import BaseModel, Field, model_validator
import json


class LessonProgress(BaseModel):
    completed_content_ids: list[int] = Field(default_factory=list, max_length=1000)
    practiced: bool = False
    completed: bool = False
    speaking_scores: dict[str, float] = Field(default_factory=dict, max_length=1000)
    writing_score: float | None = Field(None, ge=0, le=100)
    writing_previous_score: float | None = Field(None, ge=0, le=100)
    writing_attempts: int = Field(0, ge=0)
    quiz_score: float | None = Field(None, ge=0, le=100)


class ResumePoint(BaseModel):
    topic_id: int = Field(gt=0)
    lesson_id: int = Field(gt=0)
    content_id: int | None = None
    step: Literal["practice", "quiz", "summary", "vocabulary"] = "practice"


class LearningStatePayload(BaseModel):
    goal: Literal["communication", "work", "study"] = "communication"
    daily_minutes: int = Field(10, ge=5, le=60)
    onboarded: bool = False
    resume: ResumePoint | None = None
    lessons: dict[str, LessonProgress] = Field(default_factory=dict, max_length=1000)
    writing_drafts: dict[str, str] = Field(default_factory=dict, max_length=1000)
    quiz_drafts: dict[str, dict] = Field(default_factory=dict, max_length=1000)

    @model_validator(mode="after")
    def limit_size(self):
        if any(len(text) > 10000 for text in self.writing_drafts.values()):
            raise ValueError("Bản nháp tối đa 10.000 ký tự.")
        if len(json.dumps(self.model_dump(), ensure_ascii=False)) > 250000:
            raise ValueError("Dữ liệu học tập vượt giới hạn lưu trữ.")
        return self
