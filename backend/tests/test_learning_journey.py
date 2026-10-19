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
from app.models.flashcard import FlashcardDeck, Flashcard
from app.api.v1.endpoints import learning, flashcard, auth


class LearningJourneyTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)
        with self.session() as db:
            db.add_all([User(id=1, email="one@example.com", full_name="One", password_hash="unused"), User(id=2, email="two@example.com", full_name="Two", password_hash="unused")])
            db.commit()
        app = FastAPI()
        app.include_router(learning.router, prefix="/learning")
        app.include_router(flashcard.router, prefix="/flashcards")
        app.include_router(auth.router, prefix="/auth")
        def database():
            with self.session() as db:
                yield db
        app.dependency_overrides[get_db] = database
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def headers(self, user_id):
        return {"Authorization": f"Bearer {create_access_token(user_id)}"}

    def test_state_requires_login_and_is_scoped_to_the_owner(self):
        self.assertEqual(self.client.get("/learning/me").status_code, 401)
        payload = {"goal": "work", "writing_drafts": {"free": "Private draft"}, "resume": {"topic_id": 1, "lesson_id": 2}, "lessons": {"2": {"practiced": True, "completed": True}}}
        self.assertEqual(self.client.put("/learning/me", headers=self.headers(1), json=payload).status_code, 200)
        self.assertEqual(self.client.get("/learning/me", headers=self.headers(1)).json()["writing_drafts"]["free"], "Private draft")
        self.assertEqual(self.client.get("/learning/me", headers=self.headers(2)).json()["writing_drafts"], {})

    def test_state_validates_goals_and_draft_size(self):
        self.assertEqual(self.client.put("/learning/me", headers=self.headers(1), json={"daily_minutes": -1}).status_code, 422)
        self.assertEqual(self.client.put("/learning/me", headers=self.headers(1), json={"writing_drafts": {"free": "a" * 10001}}).status_code, 422)

    def test_saved_words_are_private_deduplicated_and_reviewable(self):
        payload = {"word": "Hello", "meaning": "Xin chào"}
        first = self.client.post("/flashcards/saved", headers=self.headers(1), json=payload)
        self.assertEqual(first.status_code, 200)
        card = first.json()
        second = self.client.post("/flashcards/saved", headers=self.headers(1), json={**payload, "word": "hello"})
        self.assertEqual(second.json()["id"], card["id"])
        own = self.client.get("/flashcards/review", headers=self.headers(1)).json()
        self.assertEqual(len(own), 1)
        self.assertEqual(self.client.get("/flashcards/review", headers=self.headers(2)).json(), [])
        self.assertEqual(self.client.get(f"/flashcards/decks/{card['deck_id']}", headers=self.headers(2)).status_code, 404)
        self.assertEqual(self.client.post(f"/flashcards/cards/{card['id']}/review", headers=self.headers(2), json={"is_remembered": True}).status_code, 404)
        result = self.client.post(f"/flashcards/cards/{card['id']}/review", headers=self.headers(1), json={"is_remembered": False})
        self.assertEqual(result.status_code, 200)
        self.assertIsNotNone(result.json()["next_review_at"])

    def test_profile_preferences_save_together_and_preserve_learning_state(self):
        state = {"writing_drafts": {"free": "My draft"}, "lessons": {"5": {"completed": True}}, "resume": {"topic_id": 2, "lesson_id": 5}}
        self.client.put("/learning/me", headers=self.headers(1), json=state)
        payload = {"full_name": "  New name  ", "target_level": "Advanced", "goal": "work", "daily_minutes": 20}
        response = self.client.put("/auth/preferences", headers=self.headers(1), json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["full_name"], "New name")
        self.assertEqual(response.json()["user"]["target_level"], "Advanced")
        saved = self.client.get("/learning/me", headers=self.headers(1)).json()
        self.assertEqual(saved["goal"], "work")
        self.assertEqual(saved["daily_minutes"], 20)
        self.assertTrue(saved["onboarded"])
        self.assertEqual(saved["writing_drafts"]["free"], "My draft")
        self.assertTrue(saved["lessons"]["5"]["completed"])
        self.assertEqual(saved["resume"]["lesson_id"], 5)
        profile = self.client.get("/auth/me", headers=self.headers(1)).json()
        self.assertEqual(profile["full_name"], "New name")
        other = self.client.get("/auth/me", headers=self.headers(2)).json()
        self.assertEqual(other["full_name"], "Two")

    def test_profile_preferences_require_login_and_reject_invalid_values(self):
        payload = {"full_name": "New name", "target_level": "Advanced", "goal": "work", "daily_minutes": 20}
        self.assertEqual(self.client.put("/auth/preferences", json=payload).status_code, 401)
        for changes in [{"full_name": "   "}, {"full_name": "a" * 101}, {"target_level": "unknown"}, {"goal": "invalid"}, {"daily_minutes": 0}, {"email": "other@example.com"}]:
            self.assertEqual(self.client.put("/auth/preferences", headers=self.headers(1), json={**payload, **changes}).status_code, 422)
        self.assertEqual(self.client.get("/auth/me", headers=self.headers(1)).json()["full_name"], "One")

    def test_flashcard_notes_are_private_idempotent_and_survive_workspace_updates(self):
        with self.session() as db:
            db.add_all([FlashcardDeck(id=1, title='Public', is_public=True),
                        FlashcardDeck(id=2, title='Private', is_public=False, user_id=2)])
            db.flush()
            db.add_all([Flashcard(id=1, deck_id=1, word='Hello', meaning='Greeting'),
                        Flashcard(id=2, deck_id=2, word='Secret', meaning='Private')])
            db.commit()
        route = '/flashcards/cards/1/note'
        self.assertEqual(self.client.put(route, json={'is_noted': True}).status_code, 401)
        self.assertEqual(self.client.get('/flashcards/cards').status_code, 401)
        for _ in range(2):
            response = self.client.put(route, headers=self.headers(1), json={'is_noted': True})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()['is_noted'])
        self.assertEqual(self.client.put('/flashcards/cards/2/note', headers=self.headers(1), json={'is_noted': True}).status_code, 404)
        self.assertEqual(self.client.put('/flashcards/cards/999/note', headers=self.headers(1), json={'is_noted': True}).status_code, 404)
        self.assertEqual(self.client.get('/flashcards/cards?noted_only=true', headers=self.headers(2)).json(), [])
        noted = self.client.get('/flashcards/cards?noted_only=true', headers=self.headers(1)).json()
        self.assertEqual([card['id'] for card in noted], [1])
        self.assertTrue(noted[0]['is_noted'])
        self.client.put('/learning/me', headers=self.headers(1), json={'writing_drafts': {'free': 'Keep this draft'}})
        self.client.put('/auth/preferences', headers=self.headers(1), json={
            'full_name': 'One', 'target_level': 'Beginner', 'goal': 'work', 'daily_minutes': 20})
        self.assertEqual(len(self.client.get('/flashcards/cards?noted_only=true', headers=self.headers(1)).json()), 1)
        self.assertEqual(self.client.get('/flashcards/cards?deck_id=2', headers=self.headers(1)).json(), [])
        self.assertEqual(self.client.get('/flashcards/cards?noted_only=true&deck_id=2', headers=self.headers(1)).json(), [])
        self.client.put(route, headers=self.headers(1), json={'is_noted': False})
        self.assertEqual(self.client.get('/flashcards/cards?noted_only=true', headers=self.headers(1)).json(), [])
        cards = self.client.get('/flashcards/cards', headers=self.headers(1)).json()
        self.assertEqual([card['id'] for card in cards], [1])
        self.assertFalse(cards[0]['is_noted'])
        self.assertEqual(self.client.get('/learning/me', headers=self.headers(1)).json()['writing_drafts']['free'], 'Keep this draft')


if __name__ == "__main__":
    unittest.main()
