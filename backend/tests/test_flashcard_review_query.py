from datetime import datetime, timedelta
import unittest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

import app.models
from app.core.database import Base
from app.models.user import User
from app.models.flashcard import FlashcardDeck, Flashcard, UserFlashcardProgress
from app.services.flashcard_service import get_cards_to_review


class FlashcardReviewQueryTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://')
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)
        with self.session.begin() as db:
            db.add_all([User(id=key, email=f'{key}@example.com', full_name='Learner', password_hash='unused') for key in (1, 2)])
            db.add_all([
                FlashcardDeck(id=1, title='Public', is_public=True),
                FlashcardDeck(id=2, title='Mine', is_public=False, user_id=1),
                FlashcardDeck(id=3, title='Other user', is_public=False, user_id=2),
            ])
            db.flush()
            db.add_all([Flashcard(id=key, deck_id=1, word=f'word{key}', meaning='meaning') for key in range(1, 97)])
            db.add(Flashcard(id=97, deck_id=2, word='private1', meaning='meaning'))
            db.add(Flashcard(id=98, deck_id=3, word='private2', meaning='meaning'))
            db.flush()
            now = datetime.utcnow()
            # Another user's schedule must neither exclude cards nor duplicate results.
            db.add_all([UserFlashcardProgress(user_id=2, flashcard_id=key, next_review_at=now + timedelta(days=2)) for key in range(1, 97)])
            db.add_all([UserFlashcardProgress(user_id=1, flashcard_id=key, next_review_at=now + timedelta(days=1)) for key in range(1, 22)])
            db.add(UserFlashcardProgress(user_id=1, flashcard_id=22, next_review_at=now - timedelta(days=1)))
            db.add(UserFlashcardProgress(user_id=1, flashcard_id=23, next_review_at=None))

    def tearDown(self):
        self.engine.dispose()

    def test_review_uses_one_select_and_keeps_due_new_and_unscheduled_cards(self):
        selects = []
        def count(conn, cursor, statement, parameters, context, executemany):
            if statement.lstrip().upper().startswith('SELECT'):
                selects.append(statement)
        event.listen(self.engine, 'before_cursor_execute', count)
        try:
            with self.session() as db:
                ids = [card.id for card in get_cards_to_review(db, user_id=1)]
            self.assertEqual(ids, list(range(22, 98)))
            self.assertEqual(len(selects), 1)
        finally:
            event.remove(self.engine, 'before_cursor_execute', count)

    def test_deck_filter_and_private_deck_access_remain_scoped_to_owner(self):
        with self.session() as db:
            self.assertEqual([card.id for card in get_cards_to_review(db, 1, 1)], list(range(22, 97)))
            self.assertEqual([card.id for card in get_cards_to_review(db, 1, 2)], [97])
            self.assertEqual(get_cards_to_review(db, 1, 3), [])
            self.assertEqual([card.id for card in get_cards_to_review(db, 2, 3)], [98])


if __name__ == '__main__':
    unittest.main()
