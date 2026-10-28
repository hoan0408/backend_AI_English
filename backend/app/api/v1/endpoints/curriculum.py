from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.curriculum import TopicLevelEnum, LessonTypeEnum
from app.schemas.curriculum import (
    TopicCreate, TopicResponse, TopicDetailResponse,
    LessonCreate, LessonResponse, LessonDetailResponse,
    LessonContentCreate, LessonContentResponse
)
from app.services import curriculum_service

router = APIRouter()

# In-memory RAM caches to accelerate curriculum loading to < 1ms
_LESSON_DETAIL_CACHE = {}
_TOPICS_CACHE = {}
_LESSONS_BY_TOPIC_CACHE = {}
_ALL_LESSONS_CACHE = {}

def clear_curriculum_cache():
    _LESSON_DETAIL_CACHE.clear()
    _TOPICS_CACHE.clear()
    _LESSONS_BY_TOPIC_CACHE.clear()
    _ALL_LESSONS_CACHE.clear()

# --- TOPICS ---
@router.get("/topics", response_model=List[TopicResponse], summary="Lấy danh sách chủ đề theo trình độ")
def list_topics(
    level: Optional[TopicLevelEnum] = Query(None, description="Lọc theo trình độ: Beginner, Intermediate, Advanced"),
    db: Session = Depends(get_db)
):
    cache_key = level.value if level else "ALL"
    if cache_key in _TOPICS_CACHE:
        return _TOPICS_CACHE[cache_key]
    res = curriculum_service.get_topics(db, level=level)
    _TOPICS_CACHE[cache_key] = res
    return res

@router.post("/topics", response_model=TopicResponse, status_code=status.HTTP_201_CREATED, summary="Tạo chủ đề mới")
def create_new_topic(
    topic_in: TopicCreate,
    db: Session = Depends(get_db)
):
    clear_curriculum_cache()
    return curriculum_service.create_topic(db, topic_in)

# --- LESSONS ---
@router.get("/topics/{topic_id}/lessons", response_model=List[LessonResponse], summary="Lấy danh sách bài học của một chủ đề")
def list_lessons_by_topic(
    topic_id: int,
    type: Optional[LessonTypeEnum] = Query(None, description="Lọc bài học theo loại: SPEAKING hoặc WRITING"),
    db: Session = Depends(get_db)
):
    cache_key = f"{topic_id}_{type.value if type else 'ALL'}"
    if cache_key in _LESSONS_BY_TOPIC_CACHE:
        return _LESSONS_BY_TOPIC_CACHE[cache_key]
    topic = curriculum_service.get_topic_by_id(db, topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Không tìm thấy chủ đề.")
    res = curriculum_service.get_lessons_by_topic(db, topic_id=topic_id, lesson_type=type)
    _LESSONS_BY_TOPIC_CACHE[cache_key] = res
    return res

@router.post("/lessons", response_model=LessonResponse, status_code=status.HTTP_201_CREATED, summary="Tạo bài học mới")
def create_new_lesson(
    lesson_in: LessonCreate,
    db: Session = Depends(get_db)
):
    clear_curriculum_cache()
    topic = curriculum_service.get_topic_by_id(db, lesson_in.topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic ID không tồn tại.")
    return curriculum_service.create_lesson(db, lesson_in)

@router.get("/lessons", response_model=List[LessonResponse], summary="Danh sách bài học, lọc theo kỹ năng")
def list_lessons(type: Optional[LessonTypeEnum] = Query(None), db: Session = Depends(get_db)):
    cache_key = type.value if type else "ALL"
    if cache_key in _ALL_LESSONS_CACHE:
        return _ALL_LESSONS_CACHE[cache_key]
    res = curriculum_service.get_lessons(db, lesson_type=type)
    _ALL_LESSONS_CACHE[cache_key] = res
    return res

@router.get("/lessons/{lesson_id}", response_model=LessonDetailResponse, summary="Lấy chi tiết bài học kèm các câu mẫu")
def get_lesson_detail(
    lesson_id: int,
    db: Session = Depends(get_db)
):
    if lesson_id in _LESSON_DETAIL_CACHE:
        return _LESSON_DETAIL_CACHE[lesson_id]
        
    lesson = curriculum_service.get_lesson_by_id(db, lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài học.")
    contents = curriculum_service.get_lesson_contents(db, lesson_id)
    
    resp = LessonDetailResponse(
        id=lesson.id,
        topic_id=lesson.topic_id,
        title=lesson.title,
        type=lesson.type,
        order_index=lesson.order_index,
        created_at=lesson.created_at,
        contents=[LessonContentResponse.model_validate(c) for c in contents]
    )
    _LESSON_DETAIL_CACHE[lesson_id] = resp
    return resp

# --- LESSON CONTENTS ---
@router.post("/lessons/{lesson_id}/contents", response_model=LessonContentResponse, status_code=status.HTTP_201_CREATED, summary="Thêm câu mẫu cho bài học")
def add_content_to_lesson(
    lesson_id: int,
    content_in: LessonContentCreate,
    db: Session = Depends(get_db)
):
    clear_curriculum_cache()
    lesson = curriculum_service.get_lesson_by_id(db, lesson_id)
    if not lesson:
        raise HTTPException(status_code=404, detail="Bài học không tồn tại.")
    return curriculum_service.create_lesson_content(db, lesson_id, content_in)
