import numpy as np
from django.contrib.auth import get_user_model
from django.test import TestCase

from behavior.models import ReadingEvent, ReadingSession
from library.models import Book, Category
from . import services

User = get_user_model()


class AnalyticsTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="文学", slug="c")
        self.book = Book.objects.create(title="书", author="作者", category=self.cat)
        self.user = User.objects.create_user(username="u1", password="pass123456", role="reader")

    def test_overview_counts(self):
        ReadingEvent.objects.create(user=self.user, book=self.book, event_type="view")
        ReadingSession.objects.create(user=self.user, book=self.book, duration_seconds=600, progress=50)
        data = services.overview()
        self.assertEqual(data["books"], 1)
        self.assertEqual(data["events"], 1)
        self.assertEqual(data["total_minutes"], 10.0)
        self.assertEqual(data["avg_progress"], 50.0)
        self.assertEqual(data["completion_rate"], 0.0)
        self.assertEqual(data["sessions"], 1)

    def test_kmeans_returns_labels(self):
        X = np.array([[0, 0], [0.1, 0.1], [5, 5], [5.1, 5.1]])
        labels, centers = services.kmeans(X, k=2)
        self.assertEqual(len(labels), 4)
        self.assertEqual(len(set(labels.tolist())), 2)
        self.assertIn(labels[0], [labels[1], labels[2], labels[3]])

    def test_user_clusters(self):
        ReadingSession.objects.create(user=self.user, book=self.book, duration_seconds=100, progress=80)
        data = services.user_clusters(k=2)
        self.assertTrue(data["clusters"])
        self.assertTrue(all("cluster_id" in f for f in data["features"]))

    def test_category_distribution(self):
        ReadingSession.objects.create(user=self.user, book=self.book, duration_seconds=120)
        rows = services.category_distribution()
        self.assertEqual(rows[0]["name"], "文学")
        self.assertEqual(rows[0]["minutes"], 2.0)
