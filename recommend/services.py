"""推荐服务：从数据库构建行为矩阵与图书特征，并对外提供推荐接口。"""
from collections import defaultdict

from django.db.models import Sum

from library.models import Book
from behavior.models import Favorite, Rating, ReadingEvent, ReadingSession
from . import algorithms


def _load_books():
    books = {}
    for b in Book.objects.select_related("category").prefetch_related("tags"):
        tags = [t.name for t in b.tags.all()]
        books[b.id] = {
            "id": b.id,
            "title": b.title,
            "author": b.author,
            "category": b.category.name,
            "category_id": b.category_id,
            "tags": tags,
            "view_count": b.view_count,
            "click_count": b.click_count,
            "favorite_count": b.favorite_count,
            "read_count": b.read_count,
            "finish_count": b.finish_count,
            "rating_count": b.rating_count,
            "rating_avg": b.rating_avg,
            "description": b.description,
        }
    return books


def _load_interactions():
    data = defaultdict(lambda: defaultdict(float))
    rows = ReadingEvent.objects.exclude(book__isnull=True).values_list(
        "user_id", "book_id", "event_type", "progress"
    )
    for uid, bid, etype, progress in rows:
        w = algorithms.event_weight(etype, progress)
        if w:
            data[uid][bid] += w
    for uid, bid, score in Rating.objects.values_list("user_id", "book_id", "score"):
        data[uid][bid] += 2.0 + float(score) * 0.6
    return {u: dict(items) for u, items in data.items()}


def _fingerprint():
    return (
        Book.objects.count(),
        ReadingEvent.objects.order_by("-id").values_list("id", flat=True).first(),
        Rating.objects.count(),
        Favorite.objects.count(),
    )


_STATE = {"fp": None}


def get_state(force=False):
    """构建并缓存推荐所需状态：图书、特征、交互矩阵、物品相似度、热门度。"""
    fp = _fingerprint()
    if force or _STATE.get("fp") != fp or "books" not in _STATE:
        books = _load_books()
        interactions = _load_interactions()
        features = algorithms.book_features(books.values())
        sim = algorithms.item_similarity(interactions)
        pop = algorithms.popularity_scores(books.values())
        _STATE.update(
            {"fp": fp, "books": books, "interactions": interactions,
             "features": features, "sim": sim, "pop": pop}
        )
    return _STATE


def recommend_for_user(user, n=10, force=False):
    st = get_state(force)
    pref = []
    if user and user.is_authenticated:
        pref = list(user.preferred_categories.values_list("name", flat=True))
    recs = algorithms.recommend(
        user.id if (user and user.is_authenticated) else None,
        st["interactions"], st["features"], st["sim"], st["pop"], st["books"],
        n=n, preferred_categories=pref,
    )
    # 补充图书信息
    for r in recs:
        r["book"] = st["books"].get(r["book_id"])
    return recs


def recommend_books(user, n=10, force=False):
    """返回图书对象列表（用于模板渲染），保持推荐顺序。"""
    from library.models import Book as B

    recs = recommend_for_user(user, n=n, force=force)
    ids = [r["book_id"] for r in recs]
    if not ids:
        return []
    by_id = {b.id: b for b in B.objects.filter(id__in=ids).select_related("category").prefetch_related("tags")}
    out = []
    for r in recs:
        b = by_id.get(r["book_id"])
        if b:
            out.append({"book": b, "score": r["score"], "reason": r["reason"],
                        "components": {"cf": r["cf"], "content": r["content"], "popular": r["popular"]}})
    return out


def similar_books_for(book, n=6, force=False):
    from library.models import Book as B

    st = get_state(force)
    res = algorithms.similar_books(
        book.id, st["features"], st["sim"], st["books"], n=n
    )
    ids = [r["book_id"] for r in res]
    by_id = {b.id: b for b in B.objects.filter(id__in=ids).select_related("category").prefetch_related("tags")}
    out = []
    for r in res:
        b = by_id.get(r["book_id"])
        if b:
            out.append({"book": b, "score": r["score"], "reason": r["reason"]})
    return out


def popular_books(n=10):
    from library.models import Book as B

    return list(
        B.objects.select_related("category").prefetch_related("tags")
        .order_by("-favorite_count", "-read_count", "-view_count")[:n]
    )


def user_profile(user):
    """用户画像摘要：偏好分类/标签 + 阅读统计。"""
    st = get_state()
    items = st["interactions"].get(user.id, {})
    books = st["books"]
    cat_w = defaultdict(float)
    tag_w = defaultdict(float)
    for bid, w in items.items():
        b = books.get(bid)
        if not b:
            continue
        cat_w[b["category"]] += w
        for t in b["tags"]:
            tag_w[t] += w
    total = sum(cat_w.values()) or 1.0
    cats = sorted(cat_w.items(), key=lambda x: -x[1])
    tags = sorted(tag_w.items(), key=lambda x: -x[1])
    sessions = ReadingSession.objects.filter(user=user)
    agg = sessions.aggregate(total_seconds=Sum("duration_seconds"))
    return {
        "categories": [(k, round(v / total * 100, 1)) for k, v in cats[:5]],
        "tags": [(k, round(v, 1)) for k, v in tags[:10]],
        "total_books": len(items),
        "total_seconds": agg.get("total_seconds") or 0,
        "sessions": sessions.count(),
        "finished": sessions.filter(finished=True).count(),
    }
