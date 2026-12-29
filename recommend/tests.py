from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from library.models import Book, Category, Tag
from . import algorithms, services

User = get_user_model()


class AlgorithmTests(TestCase):
    def setUp(self):
        self.cat1 = Category.objects.create(name="文学", slug="c1")
        self.cat2 = Category.objects.create(name="历史", slug="c2")
        self.t1 = Tag.objects.create(name="经典", slug="t1")
        self.t2 = Tag.objects.create(name="历史", slug="t2")
        self.b1 = Book.objects.create(title="书A", author="甲", category=self.cat1)
        self.b2 = Book.objects.create(title="书B", author="乙", category=self.cat1)
        self.b3 = Book.objects.create(title="书C", author="丙", category=self.cat2)
        self.b1.tags.add(self.t1)
        self.b2.tags.add(self.t1)
        self.b3.tags.add(self.t2)

    def test_build_interactions_weights(self):
        rows = [(1, 10, "view", 0), (1, 10, "favorite", 0), (2, 10, "read_finish", 0), (1, 11, "read_progress", 50)]
        data = algorithms.build_interactions(rows)
        self.assertAlmostEqual(data[1][10], 1.0 + 3.0)
        self.assertAlmostEqual(data[1][11], 2.0)
        self.assertAlmostEqual(data[2][10], 4.0)

    def test_item_similarity(self):
        interactions = {1: {1: 2.0, 2: 1.0}, 2: {1: 3.0, 2: 2.0}, 3: {1: 1.0, 3: 4.0}}
        sim = algorithms.item_similarity(interactions)
        self.assertGreater(sim[1][2], 0)
        self.assertNotIn(3, sim.get(2, {}))
        self.assertTrue(0 < sim[1][2] <= 1)

    def test_content_recommendation_for_cold_user(self):
        books = {
            1: {"id": 1, "title": "书A", "category": "文学", "tags": ["经典"]},
            2: {"id": 2, "title": "书B", "category": "文学", "tags": ["经典"]},
            3: {"id": 3, "title": "书C", "category": "历史", "tags": ["历史"]},
        }
        feats = algorithms.book_features(books.values())
        pop = {"1": 0.1, "2": 0.1, "3": 0.1}
        recs = algorithms.recommend(99, {}, feats, {}, pop, books, n=2, preferred_categories=["文学"])
        self.assertEqual(len(recs), 2)
        self.assertEqual({r["book_id"] for r in recs}, {1, 2})

    def test_recommend_excludes_interacted(self):
        books = {
            1: {"id": 1, "title": "A", "category": "文学", "tags": ["经典"]},
            2: {"id": 2, "title": "B", "category": "文学", "tags": ["经典"]},
            3: {"id": 3, "title": "C", "category": "历史", "tags": ["历史"]},
        }
        feats = algorithms.book_features(books.values())
        interactions = {7: {1: 5.0}}
        sim = algorithms.item_similarity(interactions)
        pop = algorithms.popularity_scores(books.values())
        recs = algorithms.recommend(7, interactions, feats, sim, pop, books, n=3)
        self.assertTrue(all(r["book_id"] != 1 for r in recs))
        self.assertEqual(len(recs), 2)


class ServiceAndPermissionTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="文学", slug="c")
        for i in range(4):
            Book.objects.create(title=f"书{i}", author="作者", category=self.cat)
        self.reader = User.objects.create_user(username="r1", password="pass123456", role="reader")
        self.staff = User.objects.create_user(
            username="admin_test", password="pass123456", role="admin", is_staff=True, is_superuser=True
        )

    def test_service_cold_start(self):
        self.reader.preferred_categories.set([self.cat])
        recs = services.recommend_books(self.reader, n=3)
        self.assertTrue(recs)
        self.assertTrue(all(r["reason"] for r in recs))

    def test_dashboard_permission(self):
        c = Client()
        self.assertEqual(c.get("/analytics/").status_code, 302)
        c.force_login(self.reader)
        self.assertEqual(c.get("/analytics/").status_code, 403)
        c.force_login(self.staff)
        self.assertEqual(c.get("/analytics/").status_code, 200)
