from datetime import datetime, timedelta
import unittest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

import app.models
from app.core.database import Base
from app.models.user import User
from app.models.flashcard import FlashcardDeck, Flashcard, UserFlashcardProgress
from app.services.flashcard_service import get_cards_to_review, review_card, toggle_card_reminder, get_flashcard_reminders, get_flashcards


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

    def test_browse_includes_future_cards_but_never_another_users_private_cards(self):
        with self.session() as db:
            cards = get_cards_to_review(db, 1, all_cards=True)
            self.assertEqual([card.id for card in cards], list(range(1, 98)))
            self.assertEqual(cards[0].box_level, 1)
            self.assertTrue(cards[0].has_reminder)

    def test_legacy_mastered_cards_follow_the_same_due_rules_as_other_cards(self):
        with self.session.begin() as db:
            db.add_all([
                UserFlashcardProgress(user_id=1, flashcard_id=24, status='MASTERED', next_review_at=None),
                UserFlashcardProgress(user_id=1, flashcard_id=25, status='MASTERED', next_review_at=datetime.utcnow() - timedelta(days=1)),
            ])
        with self.session() as db:
            cards = get_cards_to_review(db, 1)
            ids = [card.id for card in cards]
            self.assertIn(24, ids)
            self.assertIn(25, ids)
            mastered_ids = [card.id for card in cards if card.status == 'MASTERED']
            self.assertIn(24, mastered_ids)
            self.assertIn(25, mastered_ids)

    def test_first_recall_starts_at_one_day_then_progresses_and_forgetting_resets(self):
        with self.session() as db:
            for box, days in [(1, 1), (2, 3), (3, 7), (4, 14), (5, 30), (5, 30)]:
                progress = review_card(db, 1, 96, True)
                self.assertEqual(progress.box_level, box)
                self.assertEqual(progress.next_review_at - progress.last_reviewed_at, timedelta(days=days))
                self.assertEqual(progress.status, 'MASTERED' if box >= 5 else 'LEARNING')
            progress = review_card(db, 1, 96, False)
            self.assertEqual(progress.box_level, 1)
            self.assertEqual(progress.status, 'LEARNING')
            self.assertEqual(progress.review_count, 7)
            self.assertEqual(progress.next_review_at - progress.last_reviewed_at, timedelta(days=1))
            self.assertNotIn(96, [card.id for card in get_cards_to_review(db, 1)])

    def test_forgotten_legacy_card_can_be_scheduled_early_without_losing_history(self):
        with self.session.begin() as db:
            db.add(UserFlashcardProgress(user_id=1, flashcard_id=96, status='MASTERED', box_level=5,
                                        review_count=8, next_review_at=datetime.utcnow() + timedelta(days=30)))
        with self.session() as db:
            before = datetime.utcnow()
            progress = toggle_card_reminder(db, 1, 96, enable=True)
            self.assertEqual(progress.status, 'LEARNING')
            self.assertEqual(progress.box_level, 1)
            self.assertEqual(progress.review_count, 8)
            self.assertGreaterEqual(progress.next_review_at, before + timedelta(days=1))
            self.assertLessEqual(progress.next_review_at, datetime.utcnow() + timedelta(days=1))

    def test_flashcard_reminders_only_includes_today_and_tomorrow(self):
        with self.session() as db:
            now = datetime.utcnow()
            # Thẻ 22 có next_review_at hôm qua (< today) -> due TODAY
            # Thẻ 1 có next_review_at ngày mai (+ 1 day) -> due TOMORROW
            # Thẻ 2 có next_review_at ngày mai (+ 1 day) -> due TOMORROW
            # Thẻ 96 có next_review_at sau 30 ngày -> KHÔNG được xuất hiện
            reminders_data = get_flashcard_reminders(db, 1)
            self.assertGreaterEqual(reminders_data["today_count"], 1)
            types = [r["due_type"] for r in reminders_data["reminders"]]
            self.assertTrue(all(t in ("TODAY", "TOMORROW") for t in types))
            # Test due_only in get_flashcards
            due_cards = get_flashcards(db, 1, due_only=True)
            self.assertTrue(len(due_cards) > 0)
            self.assertIn(22, [c.id for c in due_cards])


if __name__ == '__main__':
    unittest.main()
