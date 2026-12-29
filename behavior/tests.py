import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from library.models import Book, Category
from . import services
from .models import Favorite, Rating, ReadingEvent, ReadingSession

User = get_user_model()


class BehaviorServiceTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="文学", slug="c")
        self.book = Book.objects.create(title="书", author="作者", category=self.cat)
        self.user = User.objects.create_user(username="u1", password="pass123456", role="reader")

    def test_toggle_favorite(self):
        added = services.toggle_favorite(self.user, self.book)
        self.assertTrue(added)
        self.assertEqual(Favorite.objects.filter(user=self.user, book=self.book).count(), 1)
        removed = services.toggle_favorite(self.user, self.book)
        self.assertFalse(removed)
        self.assertEqual(Favorite.objects.filter(user=self.user, book=self.book).count(), 0)
        self.assertTrue(ReadingEvent.objects.filter(user=self.user, event_type="favorite").exists())

    def test_rating_updates_book_average(self):
        services.record_rating(self.user, self.book, 5)
        self.book.refresh_from_db()
        self.assertEqual(self.book.rating_count, 1)
        self.assertEqual(self.book.rating_avg, 5.0)
        services.record_rating(self.user, self.book, 3)
        self.book.refresh_from_db()
        self.assertEqual(self.book.rating_count, 1)
        self.assertEqual(self.book.rating_avg, 3.0)
        self.assertEqual(Rating.objects.count(), 1)

    def test_reading_progress_session(self):
        services.log_read_progress(self.user, self.book, 30, 40, finished=False)
        services.log_read_progress(self.user, self.book, 60, 50, finished=False)
        session = ReadingSession.objects.get(user=self.user, book=self.book)
        self.assertEqual(session.duration_seconds, 90)
        self.assertEqual(session.progress, 60)
        self.assertFalse(session.finished)
        services.log_read_progress(self.user, self.book, 100, 20, finished=True)
        session.refresh_from_db()
        self.assertTrue(session.finished)
        self.assertEqual(session.progress, 100)
        self.assertTrue(ReadingEvent.objects.filter(user=self.user, event_type="read_finish").exists())

    def test_api_reading_progress(self):
        c = Client()
        c.force_login(self.user)
        r = c.post(
            "/api/reading/progress/",
            data=json.dumps({"book_id": self.book.id, "progress": 45, "duration_seconds": 12}),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["progress"], 45.0)
        self.assertEqual(ReadingSession.objects.count(), 1)

        r = c.post("/api/reading/progress/", data="{bad json", content_type="application/json")
        self.assertEqual(r.status_code, 400)
