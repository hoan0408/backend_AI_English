from fastapi import APIRouter
from app.api.v1.endpoints import learning
from app.api.v1.endpoints import (
    health,
    auth,
    curriculum,
    pronunciation,
    writing,
    chat,
    progress,
    dictionary,
    flashcard,
    quiz
)

api_router = APIRouter()
api_router.include_router(learning.router, prefix="/learning", tags=["Learning Journey"])

# 1. Health & Database
api_router.include_router(health.router, prefix="/health", tags=["Health Check & Database"])

# 2. Authentication & User Profile
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication & User Profile"])

# 3. Structured Curriculum
api_router.include_router(curriculum.router, prefix="/curriculum", tags=["Curriculum (Topics & Lessons)"])

# 4. Pronunciation Diagnostic AI
api_router.include_router(pronunciation.router, prefix="/pronunciation", tags=["Pronunciation Diagnostic (AI)"])

# 5. Writing Assessment & Grammar Correction (GEC)
api_router.include_router(writing.router, prefix="/writing", tags=["Writing Assessment & GEC"])

# 6. Roleplay AI Chatbot
api_router.include_router(chat.router, prefix="/chat", tags=["Roleplay AI Chatbot"])

# 7. Progress Tracking & Student Dashboard
api_router.include_router(progress.router, prefix="/progress", tags=["Progress Tracking & Dashboard"])

# 8. Dictionary (Từ điển tra cứu)
api_router.include_router(dictionary.router, prefix="/dictionary", tags=["Dictionary (Từ điển)"])

# 9. Flashcards (Thẻ ghi nhớ & Spaced Repetition)
api_router.include_router(flashcard.router, prefix="/flashcards", tags=["Flashcards (Thẻ ghi nhớ)"])

# 10. Quizzes & Tests (Bài kiểm tra đánh giá)
api_router.include_router(quiz.router, prefix="/quizzes", tags=["Quizzes & Tests (Bài kiểm tra)"])

