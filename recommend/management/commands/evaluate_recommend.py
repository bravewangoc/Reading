"""离线评测：留一法评估推荐算法（热门 / 内容 / 物品协同过滤 / 混合）。

用法：
    python manage.py evaluate_recommend
"""
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from behavior.models import Rating, ReadingEvent
from recommend import algorithms, services


class Command(BaseCommand):
    help = "留一法离线评测推荐算法，输出 Precision@K / Recall@K / 覆盖率"

    def add_arguments(self, parser):
        parser.add_argument("--k", type=int, default=10)

    def handle(self, *args, **options):
        k = options["k"]
        st = services.get_state(force=True)
        books = st["books"]
        features = st["features"]
        pop = st["pop"]

        rows = []
        for uid, bid, etype, progress, ts in ReadingEvent.objects.exclude(book__isnull=True).values_list(
            "user_id", "book_id", "event_type", "progress", "created_at"
        ):
            rows.append((uid, bid, etype, progress, ts))
        for uid, bid, score, ts in Rating.objects.values_list("user_id", "book_id", "score", "created_at"):
            rows.append((uid, bid, "rating", score, ts))

        # 训练交互矩阵 + 用户最后一次交互的图书作为测试集
        train = defaultdict(lambda: defaultdict(float))
        last_ts = defaultdict(dict)
        for uid, bid, etype, progress, ts in rows:
            if etype == "rating":
                w = 2.0 + float(progress) * 0.6
            else:
                w = algorithms.event_weight(etype, progress)
            if w:
                train[uid][bid] += w
            if bid not in last_ts[uid] or ts > last_ts[uid][bid]:
                last_ts[uid][bid] = ts

        test = {}
        for uid, books_ts in last_ts.items():
            test[uid] = max(books_ts.items(), key=lambda x: x[1])[0]
        # 剔除测试项
        interactions = {}
        for uid, test_bid in test.items():
            items = dict(train.get(uid, {}))
            items.pop(test_bid, None)
            if items:
                interactions[uid] = items
        test = {uid: test[uid] for uid in interactions}

        sim = algorithms.item_similarity(interactions)

        variants = [
            ("热门 Popularity", {"cf": 0.0, "content": 0.0, "popular": 1.0}),
            ("内容 Content", {"cf": 0.0, "content": 1.0, "popular": 0.0}),
            ("物品协同过滤 ItemCF", {"cf": 1.0, "content": 0.0, "popular": 0.0}),
            ("混合 Hybrid(0.5/0.3/0.2)", {"cf": 0.5, "content": 0.3, "popular": 0.2}),
            ("混合 Hybrid(0.7/0.2/0.1)", {"cf": 0.7, "content": 0.2, "popular": 0.1}),
            ("混合 Hybrid(0.4/0.4/0.2)", {"cf": 0.4, "content": 0.4, "popular": 0.2}),
            ("混合 Hybrid(0.3/0.5/0.2)", {"cf": 0.3, "content": 0.5, "popular": 0.2}),
            ("混合 Hybrid(0.2/0.6/0.2)", {"cf": 0.2, "content": 0.6, "popular": 0.2}),
        ]

        results = []
        total_books = len(books)
        for name, weights in variants:
            hits = 0
            recommended = set()
            for uid, items in interactions.items():
                recs = algorithms.recommend(
                    uid, {uid: items}, features, sim, pop, books, n=k, weights=weights
                )
                ids = [r["book_id"] for r in recs]
                recommended.update(ids)
                if test[uid] in ids:
                    hits += 1
            n_users = len(interactions)
            precision = hits / (n_users * k) if n_users else 0.0
            recall = hits / n_users if n_users else 0.0
            coverage = len(recommended) / total_books if total_books else 0.0
            results.append(
                {
                    "algorithm": name,
                    "weights": weights,
                    "precision": round(precision, 4),
                    "recall": round(recall, 4),
                    "coverage": round(coverage, 4),
                    "hits": hits,
                }
            )
            self.stdout.write(
                f"{name:28s} P@{k}={precision:.4f}  R@{k}={recall:.4f}  覆盖率={coverage:.4f}  命中={hits}"
            )

        out = {
            "generated_at": timezone.localtime().strftime("%Y-%m-%d %H:%M"),
            "k": k,
            "users": len(interactions),
            "books": total_books,
            "results": results,
        }
        path = Path(settings.BASE_DIR) / "data" / "eval_result.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"评测完成，结果已保存到 {path}"))
