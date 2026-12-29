"""阅读行为分析服务：统计指标、可视化数据与 K-Means 用户聚类。"""
import json
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import numpy as np
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, Sum
from django.utils import timezone

from behavior.models import Favorite, Rating, ReadingEvent, ReadingSession
from library.models import Book, Category, Tag


def overview():
    now = timezone.now()
    week_ago = now - timedelta(days=7)
    sessions = ReadingSession.objects.all()
    total_seconds = sessions.aggregate(s=Sum("duration_seconds"))["s"] or 0
    avg_progress = sessions.aggregate(p=Avg("progress"))["p"] or 0
    finished = sessions.filter(finished=True).count()
    total_sessions = sessions.count()
    readers = get_user_model().objects.filter(role="reader", is_staff=False).count()
    return {
        "books": Book.objects.count(),
        "categories": Category.objects.count(),
        "tags": Tag.objects.count(),
        "readers": readers,
        "events": ReadingEvent.objects.count(),
        "sessions": total_sessions,
        "favorites": Favorite.objects.count(),
        "ratings": Rating.objects.count(),
        "total_minutes": round(total_seconds / 60.0, 1),
        "avg_progress": round(avg_progress, 1),
        "completion_rate": round(finished / total_sessions * 100, 1) if total_sessions else 0.0,
        "week_events": ReadingEvent.objects.filter(created_at__gte=week_ago).count(),
    }


def category_distribution():
    rows = []
    for c in Category.objects.all():
        book_ids = list(c.books.values_list("id", flat=True))
        sessions = ReadingSession.objects.filter(book_id__in=book_ids)
        rows.append(
            {
                "name": c.name,
                "books": len(book_ids),
                "reads": sessions.values("user").distinct().count(),
                "minutes": round((sessions.aggregate(s=Sum("duration_seconds"))["s"] or 0) / 60.0, 1),
                "favorites": Favorite.objects.filter(book_id__in=book_ids).count(),
            }
        )
    rows.sort(key=lambda x: -x["minutes"])
    return rows


def daily_trend(days=30):
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    labels = [(start + timedelta(days=i)).strftime("%m-%d") for i in range(days)]
    idx = { (start + timedelta(days=i)): i for i in range(days)}
    views = [0] * days
    reads = [0] * days
    finishes = [0] * days
    minutes = [0.0] * days

    qs = ReadingEvent.objects.filter(created_at__date__gte=start).values_list("created_at", "event_type")
    for dt, et in qs:
        d = timezone.localtime(dt).date() if timezone.is_aware(dt) else dt.date()
        i = idx.get(d)
        if i is None:
            continue
        if et in ("view", "click"):
            views[i] += 1
        elif et in ("read_progress", "read_start"):
            reads[i] += 1
        elif et == "read_finish":
            finishes[i] += 1
    for s in ReadingSession.objects.filter(started_at__date__gte=start).values_list("started_at", "duration_seconds"):
        dt, dur = s
        d = timezone.localtime(dt).date() if timezone.is_aware(dt) else dt.date()
        i = idx.get(d)
        if i is not None:
            minutes[i] += dur / 60.0
    return {
        "labels": labels,
        "views": views,
        "reads": reads,
        "finishes": finishes,
        "minutes": [round(x, 1) for x in minutes],
    }


def hourly_distribution():
    hours = [0] * 24
    minutes = [0.0] * 24
    for started_at, dur in ReadingSession.objects.values_list("started_at", "duration_seconds"):
        h = timezone.localtime(started_at).hour
        hours[h] += 1
        minutes[h] += dur / 60.0
    return {
        "labels": [f"{h}:00" for h in range(24)],
        "sessions": hours,
        "minutes": [round(x, 1) for x in minutes],
    }


def completion_buckets():
    buckets = [("0-25%", 0, 25), ("25-50%", 25, 50), ("50-75%", 50, 75), ("75-99%", 75, 99.5), ("已完成", 99.5, 101)]
    out = []
    for name, lo, hi in buckets:
        out.append({"name": name, "value": ReadingSession.objects.filter(progress__gte=lo, progress__lt=hi).count()})
    return out


def top_books(n=10):
    rows = []
    for b in Book.objects.select_related("category").order_by("-finish_count", "-favorite_count", "-read_count")[:n]:
        rows.append(
            {
                "title": b.title,
                "author": b.author,
                "category": b.category.name,
                "reads": b.read_count,
                "finishes": b.finish_count,
                "favorites": b.favorite_count,
                "rating": b.rating_avg,
            }
        )
    return rows


def tag_cloud(n=30):
    rows = (
        Tag.objects.annotate(c=Count("books"))
        .filter(c__gt=0)
        .order_by("-c")[:n]
    )
    return [{"name": t.name, "value": t.c} for t in rows]


def kmeans(X, k, iters=60, seed=42):
    """简单 K-Means（K-Means++ 初始化），返回 labels 与 centers。"""
    X = np.asarray(X, dtype=float)
    n = len(X)
    if n == 0:
        return np.array([]), np.zeros((k, 0))
    k = min(k, n)
    rng = np.random.default_rng(seed)
    centers = [X[rng.integers(n)]]
    for _ in range(1, k):
        d2 = np.min(((X[:, None, :] - np.array(centers)[None, :, :]) ** 2).sum(-1), axis=1)
        total = d2.sum()
        if total <= 0:
            centers.append(X[rng.integers(n)])
        else:
            centers.append(X[rng.choice(n, p=d2 / total)])
    centers = np.array(centers)
    labels = np.full(n, -1)
    for _ in range(iters):
        dist = ((X[:, None, :] - centers[None, :, :]) ** 2).sum(-1)
        new_labels = dist.argmin(axis=1)
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
        for j in range(k):
            if (labels == j).any():
                centers[j] = X[labels == j].mean(axis=0)
    return labels, centers


def _zscore(X):
    X = np.asarray(X, dtype=float)
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd == 0] = 1.0
    return (X - mu) / sd


def user_features():
    """每个读者的行为特征：阅读时长、会话数、平均完成度、读完数、图书类目广度、收藏数、事件数。"""
    users = get_user_model().objects.filter(role="reader", is_staff=False)
    per_user_books = defaultdict(set)
    for uid, bid, cat in ReadingEvent.objects.exclude(book__isnull=True).values_list(
        "user_id", "book_id", "book__category__name"
    ):
        per_user_books[uid].add(cat)
    feats = []
    for u in users:
        sess = ReadingSession.objects.filter(user=u)
        agg = sess.aggregate(s=Sum("duration_seconds"), p=Avg("progress"))
        feats.append(
            {
                "user_id": u.id,
                "username": u.display_name(),
                "seconds": agg["s"] or 0,
                "sessions": sess.count(),
                "avg_progress": round(agg["p"] or 0, 1),
                "finished": sess.filter(finished=True).count(),
                "categories": len(per_user_books.get(u.id, set())),
                "favorites": Favorite.objects.filter(user=u).count(),
                "events": ReadingEvent.objects.filter(user=u).count(),
                "ratings": Rating.objects.filter(user=u).count(),
            }
        )
    return feats


_CLUSTER_NAMES = [
    ("深度阅读型", "阅读时长长、完成度高，偏好稳定的深度读者"),
    ("活跃探索型", "会话多、涉猎类目广，喜欢尝试不同主题"),
    ("轻度浏览型", "时长较短、完成度一般，以浏览和收藏为主"),
    ("低频/新读者", "行为数据少，需要冷启动推荐"),
]


def user_clusters(k=4):
    feats = user_features()
    if not feats:
        return {"labels": [], "clusters": [], "features": []}
    cols = ["seconds", "sessions", "avg_progress", "finished", "categories", "favorites", "events"]
    X = np.array([[f[c] for c in cols] for f in feats], dtype=float)
    Z = _zscore(X)
    labels, centers = kmeans(Z, k=min(k, len(feats)))

    for i, f in enumerate(feats):
        f["cluster_id"] = int(labels[i])

    clusters = []
    for j in range(int(labels.max()) + 1 if len(labels) else 0):
        idx = [i for i, lb in enumerate(labels) if lb == j]
        if not idx:
            continue
        means = {c: round(float(X[idx, ci].mean()), 1) for ci, c in enumerate(cols)}
        name, desc = _CLUSTER_NAMES[j % len(_CLUSTER_NAMES)]
        clusters.append(
            {
                "id": j,
                "name": name,
                "desc": desc,
                "size": len(idx),
                "means": means,
                "members": [feats[i]["username"] for i in idx][:8],
            }
        )
    clusters.sort(key=lambda c: -c["size"])
    return {"labels": [int(x) for x in labels], "clusters": clusters, "features": feats}


def recommend_metrics():
    """读取离线评测结果（data/eval_result.json），不存在则返回空。"""
    path = Path(settings.BASE_DIR) / "data" / "eval_result.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
