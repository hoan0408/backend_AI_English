import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import app.models
from app.core.database import Base, get_db
from app.core.security import create_access_token
from app.models.user import User
from app.models.quiz import Quiz, QuizQuestion, QuizAnswer, UserQuizAttempt, UserQuizDetail
from app.api.v1.endpoints import quiz


class QuizFeedbackTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)
        with self.session.begin() as db:
            db.add(User(id=1, email='learner@example.com', full_name='Learner', password_hash='unused'))
            db.add_all([Quiz(id=1, title='Practice'), Quiz(id=2, title='Other')])
            db.flush()
            db.add_all([QuizQuestion(id=1, quiz_id=1, question_text='Choose hello', explanation='A greeting', question_type='MULTIPLE_CHOICE'),
                        QuizQuestion(id=2, quiz_id=1, question_text='Fill hello', explanation='A greeting', question_type='FILL_BLANK'),
                        QuizQuestion(id=3, quiz_id=2, question_text='Other question')])
            db.flush()
            db.add_all([QuizAnswer(id=1, question_id=1, answer_text='Hello', is_correct=True),
                        QuizAnswer(id=2, question_id=1, answer_text='Goodbye', is_correct=False),
                        QuizAnswer(id=3, question_id=2, answer_text='hello', is_correct=True),
                        QuizAnswer(id=4, question_id=3, answer_text='Other', is_correct=True)])
        app = FastAPI()
        app.include_router(quiz.router, prefix='/quizzes')
        def database():
            with self.session() as db:
                yield db
        app.dependency_overrides[get_db] = database
        self.client = TestClient(app)
        self.headers = {'Authorization': f'Bearer {create_access_token(1)}'}

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def check(self, payload, quiz_id=1):
        return self.client.post(f'/quizzes/{quiz_id}/check', json=payload, headers=self.headers)

    def test_feedback_grades_choice_without_creating_attempts(self):
        correct = self.check({'question_id': 1, 'selected_answer_id': 1})
        wrong = self.check({'question_id': 1, 'selected_answer_id': 2})
        self.assertEqual(correct.status_code, 200)
        self.assertTrue(correct.json()['is_correct'])
        self.assertFalse(wrong.json()['is_correct'])
        self.assertEqual(wrong.json()['correct_answer_id'], 1)
        self.assertEqual(wrong.json()['correct_answer_text'], 'Hello')
        self.assertEqual(wrong.json()['explanation'], 'A greeting')
        with self.session() as db:
            self.assertEqual(db.query(UserQuizAttempt).count(), 0)
            self.assertEqual(db.query(UserQuizDetail).count(), 0)

    def test_fill_feedback_and_final_submission_have_matching_grades(self):
        answers = [{'question_id': 1, 'selected_answer_id': 2}, {'question_id': 2, 'user_input_text': '  HELLO  '}]
        feedback = [self.check(answer).json() for answer in answers]
        final = self.client.post('/quizzes/1/submit', json={'answers': answers}, headers=self.headers)
        self.assertEqual(final.status_code, 200)
        self.assertEqual(final.json()['score'], 50)
        self.assertEqual([row['is_correct'] for row in feedback], [row['is_correct'] for row in final.json()['details']])
        with self.session() as db:
            self.assertEqual(db.query(UserQuizAttempt).count(), 1)

    def test_feedback_rejects_wrong_question_or_answer_and_requires_login(self):
        self.assertEqual(self.client.post('/quizzes/1/check', json={'question_id': 1, 'selected_answer_id': 1}).status_code, 401)
        self.assertEqual(self.check({'question_id': 3, 'selected_answer_id': 4}).status_code, 404)
        self.assertEqual(self.check({'question_id': 1, 'selected_answer_id': 4}).status_code, 400)
        self.assertEqual(self.check({'question_id': 2, 'user_input_text': '   '}).status_code, 400)
        self.assertEqual(self.check({'question_id': 2, 'selected_answer_id': 3}).status_code, 400)
        self.assertEqual(self.check({'question_id': 1, 'selected_answer_id': 1, 'user_input_text': 'hello'}).status_code, 400)
