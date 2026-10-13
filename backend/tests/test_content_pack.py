import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models
from app.core.database import Base, get_db
from app.models.curriculum import Topic, Lesson, LessonContent
from app.models.user import User
from app.models.quiz import Quiz, QuizQuestion, QuizAnswer, UserQuizAttempt
from app.models.flashcard import FlashcardDeck, Flashcard, UserFlashcardProgress
from app.api.v1.endpoints import curriculum
from content_pack import TOPICS, LESSONS, WRITING, validate_pack
from import_content_pack import import_pack, migrate_schema


class ContentPackTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)
        with self.session.begin() as db:
            db.add_all([Topic(id=key, title=value[0], level=value[1]) for key, value in TOPICS.items()])
            db.flush()
            db.add_all([Lesson(id=key, topic_id=value[0], title=value[1], type=value[2]) for key, value in LESSONS.items()])
            db.add(User(id=1, email='learner@example.com', full_name='Learner', password_hash='unused'))
            db.flush()
            db.add(LessonContent(id=1, lesson_id=8, target_text='Original cover-letter sample'))
            db.add(Quiz(id=1, lesson_id=1, title='Original quiz'))
            db.add(FlashcardDeck(id=1, lesson_id=1, title='Original deck', is_public=True, total_cards=1))
            db.flush()
            db.add(Flashcard(id=1, deck_id=1, word='Colleague', meaning='Original meaning'))
            db.add(QuizQuestion(id=1, quiz_id=1, question_text='Original question', order_index=1))
            db.flush()
            db.add(QuizAnswer(id=1, question_id=1, answer_text='Original answer', is_correct=True))
            db.add(UserQuizAttempt(user_id=1, quiz_id=1, score=100, total_questions=1, correct_answers=1))
            db.add(UserFlashcardProgress(user_id=1, flashcard_id=1, review_count=3, box_level=2))

    def tearDown(self):
        self.engine.dispose()

    def test_pack_has_complete_structural_coverage_and_sample_lengths(self):
        self.assertEqual(validate_pack(), {'new_spoken_sentences': 18, 'writing_tasks': 3, 'questions': 60, 'vocabulary_items': 96})

    def test_import_is_idempotent_and_preserves_history_and_ids(self):
        with self.session.begin() as db:
            import_pack(db)
        models = [Topic, Lesson, LessonContent, Quiz, QuizQuestion, QuizAnswer, FlashcardDeck, Flashcard]
        with self.session() as db:
            counts = [db.query(model).count() for model in models]
            original_content_id = db.query(LessonContent).filter_by(lesson_id=8).one().id
        with self.session.begin() as db:
            import_pack(db)
        with self.session() as db:
            self.assertEqual([db.query(model).count() for model in models], counts)
            self.assertEqual(db.query(LessonContent).filter_by(lesson_id=8).one().id, original_content_id)
            self.assertEqual(db.get(Quiz, 1).title, 'Original quiz')
            self.assertEqual(db.get(QuizQuestion, 1).question_text, 'Original question')
            self.assertEqual(db.get(QuizAnswer, 1).answer_text, 'Original answer')
            self.assertEqual(db.query(UserQuizAttempt).one().score, 100)
            self.assertEqual(db.query(UserFlashcardProgress).one().review_count, 3)
            self.assertEqual(db.get(Flashcard, 1).word, 'Colleague')
            self.assertEqual(db.get(FlashcardDeck, 1).total_cards, 8)
            self.assertEqual(db.query(Flashcard).count(), 96)
            self.assertEqual(db.query(Quiz).count(), 13)
            self.assertEqual(db.query(QuizQuestion).count(), 61)
            for quiz in db.query(Quiz).filter(Quiz.id != 1):
                self.assertEqual(quiz.topic_id, db.get(Lesson, quiz.lesson_id).topic_id)
                self.assertEqual(len(quiz.questions), 5)
                for question in quiz.questions:
                    self.assertEqual(len(question.answers), 4)
                    self.assertEqual(sum(answer.is_correct for answer in question.answers), 1)
                    self.assertTrue(question.explanation)

    def test_conflicting_lesson_rolls_back_entire_import(self):
        with self.session.begin() as db:
            db.add(LessonContent(lesson_id=6, target_text='User-created content'))
        with self.assertRaises(ValueError):
            with self.session.begin() as db:
                import_pack(db)
        with self.session() as db:
            self.assertEqual(db.query(LessonContent).filter_by(lesson_id=4).count(), 0)
            self.assertEqual(db.query(LessonContent).filter_by(lesson_id=6).one().target_text, 'User-created content')
            self.assertEqual(db.query(Quiz).count(), 1)

    def test_edited_managed_quiz_is_rejected_without_replacing_attempts(self):
        with self.session.begin() as db:
            import_pack(db)
        with self.session.begin() as db:
            quiz = db.query(Quiz).filter(Quiz.id != 1).first()
            quiz.questions[0].question_text = 'Edited question'
            db.add(UserQuizAttempt(user_id=1, quiz_id=quiz.id, score=80))
        with self.assertRaises(ValueError):
            with self.session.begin() as db:
                import_pack(db)
        with self.session() as db:
            self.assertEqual(db.query(UserQuizAttempt).count(), 2)
            self.assertTrue(db.query(QuizQuestion).filter_by(question_text='Edited question').first())

    def test_wrong_topic_prevents_import(self):
        with self.session.begin() as db:
            db.get(Lesson, 12).topic_id = 1
        with self.assertRaises(ValueError):
            with self.session.begin() as db:
                import_pack(db)
        with self.session() as db:
            self.assertEqual(db.query(Quiz).count(), 1)

    def test_writing_api_exposes_separate_prompt_guidance_and_sample(self):
        with self.session.begin() as db:
            import_pack(db)
        app = FastAPI()
        app.include_router(curriculum.router, prefix='/curriculum')
        def database():
            with self.session() as db:
                yield db
        app.dependency_overrides[get_db] = database
        with TestClient(app) as client:
            response = client.get('/curriculum/lessons/8')
            self.assertEqual(response.status_code, 200)
            content = response.json()['contents'][0]
            self.assertEqual(content['target_text'], WRITING[8]['prompt'])
            self.assertEqual(content['task_guidance'], WRITING[8]['guidance'])
            self.assertEqual(content['sample_text'], WRITING[8]['sample'])
            catalog = client.get('/curriculum/lessons', params={'type': 'WRITING'})
            self.assertEqual(catalog.status_code, 200)
            self.assertEqual([item['id'] for item in catalog.json()], [8, 10, 12])
            self.assertTrue(all(item['type'] == 'WRITING' for item in catalog.json()))
            self.assertEqual(client.get('/curriculum/lessons', params={'type': 'UNKNOWN'}).status_code, 422)

    def test_nullable_schema_additions_can_be_run_twice_without_data_loss(self):
        bind = create_engine('sqlite://')
        try:
            with bind.begin() as conn:
                conn.execute(text('CREATE TABLE lesson_contents (id INTEGER PRIMARY KEY, target_text TEXT NOT NULL)'))
                conn.execute(text("INSERT INTO lesson_contents VALUES (1, 'Existing text')"))
            migrate_schema(bind)
            migrate_schema(bind)
            columns = {column['name'] for column in inspect(bind).get_columns('lesson_contents')}
            self.assertTrue({'task_guidance', 'sample_text'} <= columns)
            with bind.connect() as conn:
                self.assertEqual(conn.execute(text('SELECT target_text FROM lesson_contents WHERE id=1')).scalar(), 'Existing text')
        finally:
            bind.dispose()


if __name__ == '__main__':
    unittest.main()
