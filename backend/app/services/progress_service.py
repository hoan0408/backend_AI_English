from datetime import datetime, date, timedelta, timezone
from typing import List, Tuple, Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from app.models.user import User
from app.models.practice import PracticeSession
from app.models.writing import WritingResult
from app.models.chat import Conversation, ChatMessage
from app.models.quiz import UserQuizAttempt
from app.models.flashcard import UserFlashcardProgress, Flashcard
from app.schemas.progress import (
    UserProgressDashboardResponse,
    SpeakingStats,
    WritingStats,
    ChatStats,
    QuizStats,
    FlashcardStats,
    RecentActivity,
    WeeklyDayActivity
)

# Múi giờ Việt Nam cố định (UTC+7, không có Daylight Saving Time)
VN_TIMEZONE = timezone(timedelta(hours=7))

def to_vn_datetime(dt: Optional[datetime]) -> Optional[datetime]:
    """Chuyển đổi datetime UTC từ MySQL database sang giờ Việt Nam (UTC+7)"""
    if not dt:
        return None
    if dt.tzinfo is None:
        return dt + timedelta(hours=7)
    return dt.astimezone(VN_TIMEZONE)

def to_vn_date(dt: Optional[datetime]) -> Optional[date]:
    """Trích xuất ngày (date) chuẩn xác theo giờ Việt Nam (UTC+7) để so khớp Day Streak"""
    vn_dt = to_vn_datetime(dt)
    return vn_dt.date() if vn_dt else None

def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Đảm bảo datetime trả ra JSON có timezone UTC rõ ràng (kèm đuôi Z), tránh client bị lệch múi giờ"""
    if not dt:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)

def calculate_user_streak(db: Session, user_id: int) -> Tuple[int, int, bool, List[WeeklyDayActivity]]:
    """
    Tính chuỗi ngày học tập liên tục (Day Streak) của học viên:
    - Gom tất cả các ngày có phát sinh hoạt động (nói, viết, chat bot, làm quiz, học flashcard)
    - Quy đổi toàn bộ mốc thời gian UTC từ MySQL sang múi giờ Việt Nam (UTC+7)
    - Tính số ngày học liên tục tính đến hôm nay / hôm qua
    - Tính chuỗi kỷ lục dài nhất (longest streak)
    - Xây dựng bản đồ học tập 7 ngày trong tuần hiện tại (T2 -> CN)
    """
    dates = set()

    # 1. Phiên luyện nói phát âm
    for row in db.query(PracticeSession.created_at).filter(PracticeSession.user_id == user_id).all():
        d = to_vn_date(row[0])
        if d:
            dates.add(d)

    # 2. Phiên chấm bài viết
    for row in db.query(WritingResult.created_at).filter(WritingResult.user_id == user_id).all():
        d = to_vn_date(row[0])
        if d:
            dates.add(d)

    # 3. Lượt đàm thoại với AI Emma
    for row in db.query(Conversation.created_at).filter(Conversation.user_id == user_id).all():
        d = to_vn_date(row[0])
        if d:
            dates.add(d)

    # 4. Lượt làm bài trắc nghiệm Quiz
    for row in db.query(UserQuizAttempt.completed_at).filter(UserQuizAttempt.user_id == user_id).all():
        d = to_vn_date(row[0])
        if d:
            dates.add(d)

    # 5. Lượt ôn tập Flashcards
    for row in db.query(UserFlashcardProgress.last_reviewed_at).filter(UserFlashcardProgress.user_id == user_id).all():
        d = to_vn_date(row[0])
        if d:
            dates.add(d)

    # Xác định mốc 'hôm nay' chuẩn xác theo múi giờ Việt Nam (UTC+7)
    # Độc lập với múi giờ của máy chủ (dù server chạy ở US, EU hay UTC)
    now_vn = datetime.now(timezone.utc) + timedelta(hours=7)
    today = now_vn.date()
    today_studied = today in dates
    yesterday = today - timedelta(days=1)

    # Tính chuỗi liên tục hiện tại
    current_streak = 0
    if today_studied:
        check_date = today
        while check_date in dates:
            current_streak += 1
            check_date -= timedelta(days=1)
    elif yesterday in dates:
        check_date = yesterday
        while check_date in dates:
            current_streak += 1
            check_date -= timedelta(days=1)
    else:
        current_streak = 0

    # Tính kỷ lục chuỗi dài nhất
    sorted_dates = sorted(list(dates))
    longest_streak = 0
    cur = 0
    prev = None
    for d in sorted_dates:
        if prev and (d - prev).days == 1:
            cur += 1
        else:
            cur = 1
        longest_streak = max(longest_streak, cur)
        prev = d

    longest_streak = max(longest_streak, current_streak)

    # Bản đồ 7 ngày trong tuần hiện tại (Thứ 2 đến Chủ nhật) theo giờ VN
    day_labels = [
        ("T2", "Thứ Hai"),
        ("T3", "Thứ Ba"),
        ("T4", "Thứ Tư"),
        ("T5", "Thứ Năm"),
        ("T6", "Thứ Sáu"),
        ("T7", "Thứ Bảy"),
        ("CN", "Chủ Nhật")
    ]
    monday = today - timedelta(days=today.weekday())
    weekly_activity: List[WeeklyDayActivity] = []
    for i in range(7):
        target_day = monday + timedelta(days=i)
        weekly_activity.append(WeeklyDayActivity(
            day=day_labels[i][0],
            day_name=day_labels[i][1],
            date=target_day.isoformat(),
            studied=target_day in dates,
            is_today=target_day == today,
            is_future=target_day > today
        ))

    return current_streak, longest_streak, today_studied, weekly_activity

def get_user_dashboard(db: Session, user: User) -> UserProgressDashboardResponse:
    # 0. Tính Day Streak & Hoạt động tuần
    current_streak, longest_streak, today_studied, weekly_activity = calculate_user_streak(db, user.id)

    # 1. Thống kê Luyện nói (Speaking)
    sessions = db.query(PracticeSession).filter(PracticeSession.user_id == user.id).order_by(PracticeSession.created_at.desc(), PracticeSession.id.desc()).all()
    total_sessions = len(sessions)
    if total_sessions > 0:
        avg_speaking_score = round(sum(s.overall_score for s in sessions) / total_sessions, 1)
        valid_pitches = [s.average_pitch for s in sessions if s.average_pitch > 0]
        avg_pitch = round(sum(valid_pitches) / len(valid_pitches), 1) if valid_pitches else 0.0
    else:
        avg_speaking_score = 0.0
        avg_pitch = 0.0

    speaking_stats = SpeakingStats(
        total_sessions=total_sessions,
        average_score=avg_speaking_score,
        average_pitch=avg_pitch
    )

    # 2. Thống kê Bài viết (Writing)
    essays = db.query(WritingResult).filter(WritingResult.user_id == user.id).order_by(WritingResult.created_at.desc(), WritingResult.id.desc()).all()
    total_essays = len(essays)
    if total_essays > 0:
        scores = [e.overall_score for e in essays if e.overall_score is not None]
        avg_writing_score = round(sum(scores) / len(scores), 1) if scores else 0.0
        latest_band = next((e.estimated_band for e in essays if e.estimated_band), 'N/A')
    else:
        avg_writing_score = 0.0
        latest_band = "N/A"

    writing_stats = WritingStats(
        total_essays=total_essays,
        average_score=avg_writing_score,
        estimated_band=latest_band
    )

    # 3. Thống kê Chatbot
    conversations = db.query(Conversation).filter(Conversation.user_id == user.id).order_by(Conversation.created_at.desc(), Conversation.id.desc()).all()
    total_convs = len(conversations)
    if total_convs > 0:
        avg_fluency = round(sum(c.fluency_score for c in conversations) / total_convs, 1)
        conv_ids = [c.id for c in conversations]
        total_msgs = db.query(ChatMessage).filter(ChatMessage.conversation_id.in_(conv_ids)).count()
    else:
        avg_fluency = 0.0
        total_msgs = 0

    chat_stats = ChatStats(
        total_conversations=total_convs,
        total_messages=total_msgs,
        average_fluency=avg_fluency
    )

    # 4. Thống kê Trắc nghiệm (Quiz)
    all_quizzes = db.query(UserQuizAttempt).options(joinedload(UserQuizAttempt.quiz)).filter(UserQuizAttempt.user_id == user.id).all()
    total_quiz_attempts = len(all_quizzes)
    if total_quiz_attempts > 0:
        avg_quiz_score = round(sum((q.score or 0.0) for q in all_quizzes) / total_quiz_attempts, 1)
        passed_quiz_count = sum(
            1 for q in all_quizzes
            if (q.score or 0.0) >= (q.quiz.pass_score if getattr(q, 'quiz', None) and q.quiz and q.quiz.pass_score is not None else 70.0)
        )
    else:
        avg_quiz_score = 0.0
        passed_quiz_count = 0
    quiz_stats = QuizStats(
        total_attempts=total_quiz_attempts,
        average_score=avg_quiz_score,
        passed_count=passed_quiz_count
    )

    # 5. Thống kê Flashcard
    all_flashcard_progress = db.query(UserFlashcardProgress).filter(UserFlashcardProgress.user_id == user.id).all()
    total_cards_learned = len(all_flashcard_progress)
    mastered_cards_count = sum(1 for p in all_flashcard_progress if (p.box_level or 1) >= 5 or p.status == 'MASTERED')
    learning_cards_count = total_cards_learned - mastered_cards_count
    total_card_reviews = sum(p.review_count or 0 for p in all_flashcard_progress)
    flashcard_stats = FlashcardStats(
        total_cards_learned=total_cards_learned,
        mastered_count=mastered_cards_count,
        learning_count=learning_cards_count,
        total_reviews=total_card_reviews
    )

    # 6. Tập hợp hoạt động gần nhất (Timeline đa kỹ năng)
    activities: List[RecentActivity] = []
    
    for s in sessions[:5]:
        activities.append(RecentActivity(
            type="SPEAKING",
            title=f"Luyện nói: '{s.target_text[:35]}...'" if len(s.target_text) > 35 else f"Luyện nói: '{s.target_text}'",
            score=s.overall_score,
            created_at=ensure_utc(s.created_at)
        ))
    for e in essays[:5]:
        activities.append(RecentActivity(
            type="WRITING",
            title=f"Luyện viết (Band {e.estimated_band})" if e.estimated_band else "Kiểm tra bài viết",
            score=float(e.overall_score) if e.overall_score is not None else None,
            created_at=ensure_utc(e.created_at)
        ))
    for c in conversations[:5]:
        activities.append(RecentActivity(
            type="CHAT",
            title=f"Hội thoại: {c.scenario_title}",
            score=c.fluency_score,
            created_at=ensure_utc(c.created_at)
        ))
    recent_quizzes = db.query(UserQuizAttempt).options(joinedload(UserQuizAttempt.quiz)).filter(UserQuizAttempt.user_id == user.id).order_by(UserQuizAttempt.completed_at.desc(), UserQuizAttempt.id.desc()).limit(5).all()
    for q in recent_quizzes:
        quiz_title = q.quiz.title if q.quiz else "Bài trắc nghiệm"
        activities.append(RecentActivity(
            type="QUIZ",
            title=f"Trắc nghiệm: {quiz_title}",
            score=q.score,
            created_at=ensure_utc(q.completed_at)
        ))
    recent_flashcards = db.query(UserFlashcardProgress, Flashcard).join(
        Flashcard, UserFlashcardProgress.flashcard_id == Flashcard.id
    ).filter(
        UserFlashcardProgress.user_id == user.id,
        UserFlashcardProgress.last_reviewed_at.isnot(None)
    ).order_by(UserFlashcardProgress.last_reviewed_at.desc(), UserFlashcardProgress.id.desc()).limit(5).all()
    for prog, card in recent_flashcards:
        level_str = f"Level {prog.box_level}" if (prog.box_level or 1) < 5 else "Mastered"
        activities.append(RecentActivity(
            type="FLASHCARD",
            title=f"Flashcard: '{card.word}' ({level_str})",
            score=float((prog.box_level or 1) * 20),
            created_at=ensure_utc(prog.last_reviewed_at)
        ))

    # Sắp xếp mới nhất lên đầu
    activities.sort(key=lambda x: x.created_at if x.created_at else datetime.min.replace(tzinfo=timezone.utc), reverse=True)

    total_sessions_count = total_sessions + total_essays + total_convs + total_quiz_attempts + total_card_reviews

    return UserProgressDashboardResponse(
        user_id=user.id,
        full_name=user.full_name,
        target_level=user.target_level.value if hasattr(user.target_level, "value") else str(user.target_level),
        streak=current_streak,
        longest_streak=longest_streak,
        today_studied=today_studied,
        weekly_activity=weekly_activity,
        speaking=speaking_stats,
        writing=writing_stats,
        chat=chat_stats,
        quiz=quiz_stats,
        flashcard=flashcard_stats,
        total_sessions=total_sessions_count,
        recent_activities=activities[:15]
    )

