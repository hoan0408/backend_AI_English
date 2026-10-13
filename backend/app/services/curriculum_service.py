from typing import Optional, List
from sqlalchemy.orm import Session
from app.models.curriculum import Topic, Lesson, LessonContent, TopicLevelEnum, LessonTypeEnum
from app.schemas.curriculum import TopicCreate, LessonCreate, LessonContentCreate

def get_topics(db: Session, level: Optional[TopicLevelEnum] = None) -> List[Topic]:
    query = db.query(Topic)
    if level:
        query = query.filter(Topic.level == level)
    return query.order_by(Topic.id.asc()).all()

def get_topic_by_id(db: Session, topic_id: int) -> Optional[Topic]:
    return db.query(Topic).filter(Topic.id == topic_id).first()

def create_topic(db: Session, topic_in: TopicCreate) -> Topic:
    topic = Topic(
        title=topic_in.title,
        level=topic_in.level,
        description=topic_in.description,
        icon_url=topic_in.icon_url
    )
    db.add(topic)
    db.commit()
    db.refresh(topic)
    return topic

def get_lessons_by_topic(
    db: Session,
    topic_id: int,
    lesson_type: Optional[LessonTypeEnum] = None
) -> List[Lesson]:
    query = db.query(Lesson).filter(Lesson.topic_id == topic_id)
    if lesson_type:
        query = query.filter(Lesson.type == lesson_type)
    return query.order_by(Lesson.order_index.asc(), Lesson.id.asc()).all()

def get_lessons(db: Session, lesson_type: Optional[LessonTypeEnum] = None) -> List[Lesson]:
    query = db.query(Lesson)
    if lesson_type:
        query = query.filter(Lesson.type == lesson_type)
    return query.order_by(Lesson.topic_id, Lesson.order_index, Lesson.id).all()


def get_lesson_by_id(db: Session, lesson_id: int) -> Optional[Lesson]:
    return db.query(Lesson).filter(Lesson.id == lesson_id).first()

def create_lesson(db: Session, lesson_in: LessonCreate) -> Lesson:
    lesson = Lesson(
        topic_id=lesson_in.topic_id,
        title=lesson_in.title,
        type=lesson_in.type,
        order_index=lesson_in.order_index
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)
    return lesson

def create_lesson_content(db: Session, lesson_id: int, content_in: LessonContentCreate) -> LessonContent:
    content = LessonContent(
        lesson_id=lesson_id,
        target_text=content_in.target_text,
        task_guidance=content_in.task_guidance,
        sample_text=content_in.sample_text,
        ipa_guide=content_in.ipa_guide,
        hint_translation=content_in.hint_translation,
        audio_url=content_in.audio_url
    )
    db.add(content)
    db.commit()
    db.refresh(content)
    return content

def get_lesson_contents(db: Session, lesson_id: int) -> List[LessonContent]:
    return db.query(LessonContent).filter(
        LessonContent.lesson_id == lesson_id
    ).order_by(LessonContent.id.asc()).all()

