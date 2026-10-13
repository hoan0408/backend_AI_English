"""Validate, generate audio, then import reviewed material without deleting history.

python import_content_pack.py                     # read-only preflight
python import_content_pack.py --audio-only        # generate only missing local MP3s
python import_content_pack.py --apply             # backup + schema + one transaction
python import_content_pack.py --verify            # verify persisted coverage/content
"""
import argparse
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path

from sqlalchemy import inspect, text, func
from app.core.database import engine, SessionLocal
import app.models
from app.models.curriculum import Topic, Lesson, LessonContent
from app.models.quiz import Quiz, QuizQuestion, QuizAnswer
from app.models.flashcard import FlashcardDeck, Flashcard
from content_pack import TOPICS, LESSONS, NEW_DIALOGUES, WRITING, QUIZZES, VOCABULARY, validate_pack

ROOT = Path(__file__).resolve().parent
PACK_DESCRIPTION = 'Reviewed curriculum pack v1; original practice material.'


def audio_url(lesson_id, position):
    return f'/static/audio/lessons/reviewed_l{lesson_id}_{position}.mp3'


def preflight(db):
    for topic_id, (title, level) in TOPICS.items():
        row = db.get(Topic, topic_id)
        if row is None or (row.title, row.level) != (title, level):
            raise ValueError(f'Topic {topic_id} differs from the reviewed curriculum; nothing imported.')
    for lesson_id, (topic_id, title, kind) in LESSONS.items():
        row = db.get(Lesson, lesson_id)
        if row is None or (row.topic_id, row.title, row.type) != (topic_id, title, kind):
            raise ValueError(f'Lesson {lesson_id} differs from the reviewed curriculum; nothing imported.')


def migrate_schema(bind):
    existing = {column['name'] for column in inspect(bind).get_columns('lesson_contents')}
    for column in ('task_guidance', 'sample_text'):
        if column not in existing:
            # Fixed, internal column names only; nullable additions preserve existing rows.
            with bind.begin() as conn:
                conn.execute(text(f'ALTER TABLE lesson_contents ADD COLUMN {column} TEXT NULL'))


def backup_curriculum(bind):
    # Never dump users, private decks, drafts or attempts.
    queries = {
        'topics': 'SELECT * FROM topics', 'lessons': 'SELECT * FROM lessons',
        'lesson_contents': 'SELECT * FROM lesson_contents',
        'quizzes': 'SELECT * FROM quizzes', 'quiz_questions': 'SELECT * FROM quiz_questions',
        'quiz_answers': 'SELECT * FROM quiz_answers',
        'flashcard_decks': 'SELECT * FROM flashcard_decks WHERE is_public=1 AND user_id IS NULL',
        'flashcards': 'SELECT f.* FROM flashcards f JOIN flashcard_decks d ON d.id=f.deck_id WHERE d.is_public=1 AND d.user_id IS NULL',
    }
    with bind.connect() as conn:
        snapshot = {name: [dict(row) for row in conn.execute(text(sql)).mappings()] for name, sql in queries.items()}
    folder = ROOT / 'content_backups'
    folder.mkdir(exist_ok=True)
    path = folder / f'curriculum_{datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")}.json'
    path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    print(f'Curriculum backup: {path.name}')


async def generate_audio():
    import edge_tts
    voices = {'Anna': 'en-US-JennyNeural', 'David': 'en-US-GuyNeural',
              'Tom': 'en-US-ChristopherNeural', 'Sarah': 'en-US-AriaNeural', 'Alex': 'en-US-ChristopherNeural'}
    for lesson_id, lines in NEW_DIALOGUES.items():
        for position, (sentence, _) in enumerate(lines, 1):
            path = ROOT / audio_url(lesson_id, position).lstrip('/')
            if path.is_file() and path.stat().st_size > 1000:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            speaker, spoken = sentence.split(': ', 1)
            staging = path.with_suffix('.part.mp3')
            try:
                for attempt in range(3):
                    try:
                        await edge_tts.Communicate(spoken, voices[speaker]).save(str(staging))
                        if staging.stat().st_size <= 1000:
                            raise ValueError('Audio file too small')
                        staging.replace(path)
                        break
                    except Exception:
                        if attempt == 2:
                            raise
                        await asyncio.sleep(1)
            finally:
                staging.unlink(missing_ok=True)
            print(f'Audio ready: lesson {lesson_id}, sentence {position}')


def require_audio():
    for lesson_id, lines in NEW_DIALOGUES.items():
        for position in range(1, len(lines) + 1):
            path = ROOT / audio_url(lesson_id, position).lstrip('/')
            if not path.is_file() or path.stat().st_size <= 1000:
                raise ValueError(f'Audio missing: {path.name}; run --audio-only before --apply.')


def options_for(question, position):
    options = list(question['wrong'])
    options.insert(position % 4, question['correct'])
    return options


def import_pack(db):
    """Caller owns commit/rollback. Never remove/recreate existing IDs or attempts."""
    preflight(db)
    for lesson_id, lines in NEW_DIALOGUES.items():
        existing = db.query(LessonContent).filter_by(lesson_id=lesson_id).order_by(LessonContent.id).all()
        expected = [line[0] for line in lines]
        if existing and [row.target_text for row in existing] != expected:
            raise ValueError(f'Lesson {lesson_id} has other content; review before importing.')
        if not existing:
            for position, (sentence, translation) in enumerate(lines, 1):
                db.add(LessonContent(lesson_id=lesson_id, target_text=sentence,
                                    hint_translation=translation, audio_url=audio_url(lesson_id, position)))
    for lesson_id, task in WRITING.items():
        rows = db.query(LessonContent).filter_by(lesson_id=lesson_id).order_by(LessonContent.id).all()
        if len(rows) > 1:
            raise ValueError(f'Writing lesson {lesson_id} has multiple contents; review before importing.')
        row = rows[0] if rows else LessonContent(lesson_id=lesson_id)
        if not rows:
            db.add(row)
        row.target_text = task['prompt']
        row.hint_translation = task['translation']
        row.task_guidance = task['guidance']
        row.sample_text = task['sample']

    for lesson_id, questions in QUIZZES.items():
        title = f'Lesson Check: {LESSONS[lesson_id][1]}'
        matches = db.query(Quiz).filter_by(lesson_id=lesson_id, title=title).all()
        if len(matches) > 1:
            raise ValueError(f'Duplicate managed quiz for lesson {lesson_id}')
        if matches:
            quiz = matches[0]
            if quiz.description != PACK_DESCRIPTION or quiz.topic_id != LESSONS[lesson_id][0]:
                raise ValueError(f'Managed quiz for lesson {lesson_id} has been edited.')
            existing = db.query(QuizQuestion).filter_by(quiz_id=quiz.id).order_by(QuizQuestion.order_index, QuizQuestion.id).all()
            if len(existing) != len(questions):
                raise ValueError(f'Managed quiz {quiz.id} has changed; preserve history and review.')
            for position, (row, question) in enumerate(zip(existing, questions)):
                answers = db.query(QuizAnswer).filter_by(question_id=row.id).order_by(QuizAnswer.id).all()
                expected = [(answer, answer == question['correct']) for answer in options_for(question, position)]
                if (row.question_text != question['text'] or row.explanation != question['explanation']
                        or row.question_type != 'MULTIPLE_CHOICE' or row.order_index != position + 1
                        or [(answer.answer_text, bool(answer.is_correct)) for answer in answers] != expected):
                    raise ValueError(f'Managed question {row.id} has changed; preserve history and review.')
            continue
        quiz = Quiz(title=title, description=PACK_DESCRIPTION, lesson_id=lesson_id,
                    topic_id=LESSONS[lesson_id][0], pass_score=80.0)
        db.add(quiz)
        db.flush()
        for position, question in enumerate(questions):
            row = QuizQuestion(quiz_id=quiz.id, question_text=question['text'],
                               question_type='MULTIPLE_CHOICE', explanation=question['explanation'], order_index=position + 1)
            db.add(row)
            db.flush()
            for answer in options_for(question, position):
                db.add(QuizAnswer(question_id=row.id, answer_text=answer, is_correct=answer == question['correct']))

    for lesson_id, words in VOCABULARY.items():
        # Reuse the original public lesson deck, including its card IDs/progress.
        matches = db.query(FlashcardDeck).filter_by(lesson_id=lesson_id, is_public=True, user_id=None).order_by(FlashcardDeck.id).all()
        if len(matches) > 1:
            raise ValueError(f'Multiple public decks for lesson {lesson_id}; select explicitly before import.')
        deck = matches[0] if matches else FlashcardDeck(lesson_id=lesson_id, title=f'Vocabulary: {LESSONS[lesson_id][1]}',
                                                       description=PACK_DESCRIPTION, is_public=True)
        if not matches:
            db.add(deck)
        db.flush()
        cards = db.query(Flashcard).filter_by(deck_id=deck.id).all()
        by_word = {}
        for card in cards:
            key = card.word.casefold().strip()
            if key in by_word:
                raise ValueError(f'Duplicate word in deck {deck.id}: {key}')
            by_word[key] = card
        for word, meaning, example in words:
            card = by_word.get(word.casefold())
            if card is None:
                card = Flashcard(deck_id=deck.id, word=word)
                db.add(card)
            card.meaning = meaning
            card.hint_example = example
        db.flush()
        deck.total_cards = db.query(func.count(Flashcard.id)).filter_by(deck_id=deck.id).scalar()
    db.flush()


def verify(db):
    preflight(db)
    for lesson_id, (_, _, kind) in LESSONS.items():
        contents = db.query(LessonContent).filter_by(lesson_id=lesson_id).order_by(LessonContent.id).all()
        if kind == 'SPEAKING':
            assert contents, f'Empty speaking lesson {lesson_id}'
            for row in contents:
                assert row.target_text.strip() and row.hint_translation
                if row.audio_url and row.audio_url.startswith('/static/'):
                    assert (ROOT / row.audio_url.lstrip('/')).is_file(), f'Missing audio for content {row.id}'
            if lesson_id in NEW_DIALOGUES:
                assert [(row.target_text, row.hint_translation, row.audio_url) for row in contents] == [
                    (sentence, translation, audio_url(lesson_id, position))
                    for position, (sentence, translation) in enumerate(NEW_DIALOGUES[lesson_id], 1)]
        else:
            assert len(contents) == 1
            row = contents[0]
            task = WRITING[lesson_id]
            assert (row.target_text, row.task_guidance, row.sample_text, row.hint_translation) == (
                task['prompt'], task['guidance'], task['sample'], task['translation'])
        quiz = db.query(Quiz).filter_by(lesson_id=lesson_id, title=f'Lesson Check: {LESSONS[lesson_id][1]}').one()
        assert quiz.topic_id == LESSONS[lesson_id][0]
        questions = db.query(QuizQuestion).filter_by(quiz_id=quiz.id).order_by(QuizQuestion.order_index).all()
        assert len(questions) == 5
        for position, (row, expected) in enumerate(zip(questions, QUIZZES[lesson_id])):
            answers = db.query(QuizAnswer).filter_by(question_id=row.id).order_by(QuizAnswer.id).all()
            assert row.question_text == expected['text'] and row.explanation == expected['explanation']
            assert [(a.answer_text, bool(a.is_correct)) for a in answers] == [
                (answer, answer == expected['correct']) for answer in options_for(expected, position)]
        deck = db.query(FlashcardDeck).filter_by(lesson_id=lesson_id, is_public=True, user_id=None).one()
        cards = db.query(Flashcard).filter_by(deck_id=deck.id).all()
        assert len(cards) == deck.total_cards and len(cards) >= 8
        actual = {card.word.casefold(): (card.meaning, card.hint_example) for card in cards}
        for word, meaning, example in VOCABULARY[lesson_id]:
            assert actual[word.casefold()] == (meaning, example)
    return {'topics': 6, 'lessons': 12, 'speaking_lessons_with_content': 9,
            'writing_tasks_with_guidance_and_sample': 3, 'reviewed_quizzes': 12,
            'reviewed_questions': 60, 'lesson_decks': 12, 'reviewed_vocabulary_items': 96}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--audio-only', action='store_true')
    modes.add_argument('--apply', action='store_true')
    modes.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    print('Validated pack:', validate_pack())
    if args.audio_only:
        asyncio.run(generate_audio())
        require_audio()
        return
    with SessionLocal() as db:
        preflight(db)
    if args.apply:
        require_audio()
        backup_curriculum(engine)
        migrate_schema(engine)
        with SessionLocal.begin() as db:
            import_pack(db)
            print('Pre-commit verification:', verify(db))
        with SessionLocal() as db:
            print('Committed verification:', verify(db))
    elif args.verify:
        with SessionLocal() as db:
            print('Persisted verification:', verify(db))
    else:
        print('Read-only preflight passed. No data changed.')


if __name__ == '__main__':
    main()
