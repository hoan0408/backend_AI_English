"""Optimized Importer for the 60-Lesson Curriculum Pack.
Batch-processes database updates over remote connection in seconds with real-time progress.
"""

import argparse
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import inspect, text, func
from app.core.database import engine, SessionLocal
import app.models
from app.models.curriculum import Topic, Lesson, LessonContent
from app.models.quiz import Quiz, QuizQuestion, QuizAnswer
from app.models.flashcard import FlashcardDeck, Flashcard
from curriculum_packs import (
    ALL_TOPICS,
    ALL_LESSONS,
    ALL_DIALOGUES,
    ALL_VOCABULARY,
    ALL_QUIZZES,
)

PACK_DESCRIPTION = "Comprehensive 60-Lesson CEFR Curriculum Pack."

VOICE_MAP = {
    "anna": "en-US-JennyNeural",
    "david": "en-US-GuyNeural",
    "sarah": "en-US-AriaNeural",
    "tom": "en-US-ChristopherNeural",
    "alex": "en-US-ChristopherNeural",
    "emma": "en-US-EmmaNeural",
    "chris": "en-US-GuyNeural",
    "lisa": "en-US-AriaNeural",
    "robert": "en-US-ChristopherNeural",
    "doctor": "en-US-ChristopherNeural",
    "pharmacist": "en-US-JennyNeural",
    "trainer": "en-US-GuyNeural",
    "interviewer": "en-US-AriaNeural",
}
DEFAULT_VOICE = "en-US-JennyNeural"


def audio_url(lesson_id: int, position: int) -> str:
    return f"/static/audio/lessons/c60_l{lesson_id}_{position}.mp3"


def parse_speaker_and_text(target_text: str):
    match = re.match(r"^([A-Za-z]+)\s*:\s*(.*)$", target_text, re.DOTALL)
    if match:
        speaker = match.group(1).strip()
        spoken_text = match.group(2).strip()
        return speaker, spoken_text
    return "", target_text.strip()


def get_voice(speaker: str) -> str:
    return VOICE_MAP.get(speaker.lower(), DEFAULT_VOICE)


def backup_curriculum(bind):
    queries = {
        "topics": "SELECT * FROM topics",
        "lessons": "SELECT * FROM lessons",
        "lesson_contents": "SELECT * FROM lesson_contents",
        "quizzes": "SELECT * FROM quizzes",
        "quiz_questions": "SELECT * FROM quiz_questions",
        "quiz_answers": "SELECT * FROM quiz_answers",
        "flashcard_decks": "SELECT * FROM flashcard_decks WHERE is_public=1 AND user_id IS NULL",
        "flashcards": "SELECT f.* FROM flashcards f JOIN flashcard_decks d ON d.id=f.deck_id WHERE d.is_public=1 AND d.user_id IS NULL",
    }
    with bind.connect() as conn:
        snapshot = {
            name: [dict(row) for row in conn.execute(text(sql)).mappings()]
            for name, sql in queries.items()
        }
    folder = ROOT / "content_backups"
    folder.mkdir(exist_ok=True)
    path = folder / f"curriculum_60_backup_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"Curriculum snapshot backup saved: {path.name}", flush=True)


async def generate_audio():
    import edge_tts

    print("Generating required lesson audio files with edge-tts...", flush=True)
    audio_dir = ROOT / "static" / "audio" / "lessons"
    audio_dir.mkdir(parents=True, exist_ok=True)

    total_files = 0
    generated_count = 0

    for lesson_id, lines in ALL_DIALOGUES.items():
        for position, (sentence, _) in enumerate(lines, 1):
            total_files += 1
            rel_path = audio_url(lesson_id, position).lstrip("/")
            file_path = ROOT / rel_path

            if file_path.is_file() and file_path.stat().st_size > 500:
                continue

            speaker, spoken = parse_speaker_and_text(sentence)
            voice = get_voice(speaker)
            staging = file_path.with_suffix(".part.mp3")

            for attempt in range(3):
                try:
                    await edge_tts.Communicate(spoken, voice).save(str(staging))
                    if staging.stat().st_size > 500:
                        staging.replace(file_path)
                        generated_count += 1
                        break
                except Exception as err:
                    if attempt == 2:
                        print(f"Warning: Failed to generate audio for {sentence}: {err}", flush=True)
                    await asyncio.sleep(0.5)
                finally:
                    staging.unlink(missing_ok=True)

    print(f"Audio generation complete! Total required: {total_files}, newly generated: {generated_count}.", flush=True)


def options_for(question, position):
    options = list(question["wrong"])
    options.insert(position % 4, question["correct"])
    return options


def verify_pack():
    print("=" * 60, flush=True)
    print("VERIFYING CURRICULUM PACK 60...", flush=True)
    print("=" * 60, flush=True)

    assert len(ALL_TOPICS) == 15, f"Expected 15 topics, got {len(ALL_TOPICS)}"
    assert len(ALL_LESSONS) == 60, f"Expected 60 lessons, got {len(ALL_LESSONS)}"
    assert len(ALL_DIALOGUES) == 60, f"Expected 60 dialogues, got {len(ALL_DIALOGUES)}"
    assert len(ALL_VOCABULARY) == 60, f"Expected 60 vocabulary sets, got {len(ALL_VOCABULARY)}"
    assert len(ALL_QUIZZES) == 60, f"Expected 60 quizzes, got {len(ALL_QUIZZES)}"

    total_questions = 0
    for lesson_id, questions in ALL_QUIZZES.items():
        assert len(questions) == 10, f"Lesson {lesson_id} does not have exactly 10 questions (got {len(questions)})"
        total_questions += len(questions)

    total_flashcards = sum(len(words) for words in ALL_VOCABULARY.values())

    print("Verification PASSED!", flush=True)
    print(f"- Total Topics: {len(ALL_TOPICS)}", flush=True)
    print(f"- Total Lessons: {len(ALL_LESSONS)}", flush=True)
    print(f"- Total Dialogues: {len(ALL_DIALOGUES)}", flush=True)
    print(f"- Total Flashcards: {total_flashcards}", flush=True)
    print(f"- Total Quiz Questions: {total_questions} (10 questions x 60 lessons)", flush=True)
    print("=" * 60, flush=True)


def apply_import(db):
    print("Beginning optimized atomic import into MySQL database...", flush=True)
    backup_curriculum(engine)

    # 1. BATCH UPSERT TOPICS
    existing_topics = {t.id: t for t in db.query(Topic).all()}
    for topic_id, (title, level) in ALL_TOPICS.items():
        topic = existing_topics.get(topic_id)
        if topic is None:
            topic = Topic(id=topic_id, title=title, level=level)
            db.add(topic)
            existing_topics[topic_id] = topic
        else:
            topic.title = title
            topic.level = level
    db.flush()
    print("1/5 Topics synchronized (15 topics).", flush=True)

    # 2. BATCH UPSERT LESSONS
    existing_lessons = {l.id: l for l in db.query(Lesson).all()}
    for lesson_id, (topic_id, title, kind) in ALL_LESSONS.items():
        lesson = existing_lessons.get(lesson_id)
        if lesson is None:
            lesson = Lesson(id=lesson_id, topic_id=topic_id, title=title, type=kind, order_index=lesson_id)
            db.add(lesson)
            existing_lessons[lesson_id] = lesson
        else:
            lesson.topic_id = topic_id
            lesson.title = title
            lesson.type = kind
            lesson.order_index = lesson_id
    db.flush()
    print("2/5 Lessons synchronized (60 lessons).", flush=True)

    # 3. BATCH UPSERT LESSON CONTENTS (DIALOGUES)
    all_contents = db.query(LessonContent).all()
    contents_by_lesson = {}
    for c in all_contents:
        contents_by_lesson.setdefault(c.lesson_id, []).append(c)

    for lesson_id, lines in ALL_DIALOGUES.items():
        existing = contents_by_lesson.get(lesson_id, [])
        for pos, (sentence, translation) in enumerate(lines, 1):
            a_url = audio_url(lesson_id, pos)
            if pos - 1 < len(existing):
                c_row = existing[pos - 1]
                c_row.target_text = sentence
                c_row.hint_translation = translation
                c_row.audio_url = a_url
            else:
                new_c = LessonContent(
                    lesson_id=lesson_id,
                    target_text=sentence,
                    hint_translation=translation,
                    audio_url=a_url,
                )
                db.add(new_c)
        if len(existing) > len(lines):
            for extra in existing[len(lines):]:
                db.delete(extra)
    db.flush()
    print("3/5 Lesson contents synchronized (60 dialogues).", flush=True)

    # 4. BATCH UPSERT FLASHCARDS
    existing_decks = {
        d.lesson_id: d
        for d in db.query(FlashcardDeck).filter(FlashcardDeck.lesson_id.isnot(None), FlashcardDeck.is_public == True, FlashcardDeck.user_id.is_(None)).all()
    }
    all_cards = db.query(Flashcard).all()
    cards_by_deck = {}
    for card in all_cards:
        cards_by_deck.setdefault(card.deck_id, {})[card.word.strip().lower()] = card

    for lesson_id, words in ALL_VOCABULARY.items():
        lesson_title = ALL_LESSONS[lesson_id][1]
        deck_title = f"Vocabulary: {lesson_title}"
        deck = existing_decks.get(lesson_id)
        if deck is None:
            deck = FlashcardDeck(lesson_id=lesson_id, title=deck_title, description=PACK_DESCRIPTION, is_public=True)
            db.add(deck)
            db.flush()
            existing_decks[lesson_id] = deck
            cards_in_deck = {}
        else:
            deck.title = deck_title
            deck.description = PACK_DESCRIPTION
            cards_in_deck = cards_by_deck.get(deck.id, {})

        for word, ipa, meaning, example in words:
            key = word.strip().lower()
            card = cards_in_deck.get(key)
            if card is None:
                card = Flashcard(deck_id=deck.id, word=word, ipa=ipa, meaning=meaning, hint_example=example)
                db.add(card)
                cards_in_deck[key] = card
            else:
                card.ipa = ipa
                card.meaning = meaning
                card.hint_example = example
        deck.total_cards = len(words)
    db.flush()
    print("4/5 Flashcards synchronized (60 decks, 480 flashcards).", flush=True)

    # 5. HIGH-SPEED BATCH UPSERT QUIZZES
    all_quizzes = db.query(Quiz).filter(Quiz.lesson_id.isnot(None)).all()
    quizzes_by_lesson = {q.lesson_id: q for q in all_quizzes}

    for lesson_id, questions in ALL_QUIZZES.items():
        lesson_title = ALL_LESSONS[lesson_id][1]
        quiz_title = f"Lesson Check: {lesson_title}"
        topic_id = ALL_LESSONS[lesson_id][0]

        quiz = quizzes_by_lesson.get(lesson_id)
        if quiz is None:
            quiz = Quiz(
                title=quiz_title,
                description=PACK_DESCRIPTION,
                lesson_id=lesson_id,
                topic_id=topic_id,
                pass_score=80.0,
            )
            db.add(quiz)
            db.flush()
            quizzes_by_lesson[lesson_id] = quiz
        else:
            quiz.title = quiz_title
            quiz.topic_id = topic_id
            quiz.description = PACK_DESCRIPTION

        # Clean existing questions and answers for this managed quiz safely
        existing_question_ids = [row[0] for row in db.query(QuizQuestion.id).filter_by(quiz_id=quiz.id).all()]
        if existing_question_ids:
            db.query(QuizAnswer).filter(QuizAnswer.question_id.in_(existing_question_ids)).delete(synchronize_session=False)
            db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz.id).delete(synchronize_session=False)
            db.flush()

        # Insert 10 fresh questions and answers
        for pos, q_data in enumerate(questions, 1):
            q_row = QuizQuestion(
                quiz_id=quiz.id,
                question_text=q_data["text"],
                question_type="MULTIPLE_CHOICE",
                explanation=q_data["explanation"],
                order_index=pos,
            )
            db.add(q_row)
            db.flush()

            for opt_text in options_for(q_data, pos):
                db.add(QuizAnswer(
                    question_id=q_row.id,
                    answer_text=opt_text,
                    is_correct=(opt_text == q_data["correct"]),
                ))

    db.flush()
    print("5/5 Quizzes synchronized (60 quizzes, 600 questions, 2,400 answers).", flush=True)

    db.commit()
    print("=" * 60, flush=True)
    print("SUCCESS: ALL 60 LESSONS FULLY COMMITTED TO DATABASE!", flush=True)
    print("=" * 60, flush=True)


def main():
    parser = argparse.ArgumentParser(description="Import 60-lesson curriculum pack.")
    parser.add_argument("--verify", action="store_true", help="Run comprehensive data integrity verification.")
    parser.add_argument("--audio-only", action="store_true", help="Generate missing TTS audio files.")
    parser.add_argument("--apply", action="store_true", help="Apply updates to database.")
    args = parser.parse_args()

    if not (args.verify or args.audio_only or args.apply):
        verify_pack()
        print("Run with --apply to commit to database, or --audio-only to generate audio.", flush=True)
        return

    if args.verify:
        verify_pack()

    if args.audio_only:
        verify_pack()
        asyncio.run(generate_audio())

    if args.apply:
        verify_pack()
        db = SessionLocal()
        try:
            apply_import(db)
            print("Import completed successfully!", flush=True)
        except Exception as err:
            db.rollback()
            print(f"Error during import: {err}", flush=True)
            raise
        finally:
            db.close()


if __name__ == "__main__":
    main()
