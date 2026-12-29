"""阅读行为采集服务：统一写入事件，并同步更新图书统计与会话。"""
from django.db.models import Avg, Count
from django.utils import timezone

from .models import Favorite, Rating, ReadingEvent, ReadingSession

# 各类行为对“兴趣强度”的折算权重（供推荐与画像使用）
EVENT_WEIGHTS = {
    "click": 0.6,
    "view": 1.0,
    "favorite": 3.0,
    "unfavorite": -0.5,
    "read_start": 2.0,
    "read_progress": 1.5,
    "read_finish": 4.0,
    "category_jump": 0.4,
    "search": 0.3,
}


def record_event(user, event_type, book=None, duration_seconds=0, progress=0.0, meta=None, at=None):
    """写入一条行为事件（不负责统计更新）。"""
    if book is None and event_type not in ("search",):
        return None
    return ReadingEvent.objects.create(
        user=user,
        book=book,
        event_type=event_type,
        duration_seconds=max(0, int(duration_seconds or 0)),
        progress=max(0.0, min(100.0, float(progress or 0))),
        meta=meta or {},
        created_at=at or timezone.now(),
    )


def record_rating(user, book, score):
    score = max(1, min(5, int(score)))
    rating, _ = Rating.objects.update_or_create(user=user, book=book, defaults={"score": score})
    record_event(user, "rate", book=book, meta={"score": score})
    refresh_book_rating(book)
    return rating


def refresh_book_rating(book):
    agg = book.ratings.aggregate(avg=Avg("score"), cnt=Count("id"))
    book.rating_avg = round(agg["avg"] or 0.0, 2)
    book.rating_count = agg["cnt"] or 0
    book.save(update_fields=["rating_avg", "rating_count"])


def toggle_favorite(user, book):
    fav = Favorite.objects.filter(user=user, book=book).first()
    if fav:
        fav.delete()
        record_event(user, "unfavorite", book=book)
    else:
        Favorite.objects.create(user=user, book=book)
        record_event(user, "favorite", book=book)
    book.favorite_count = book.favorites.count()
    book.save(update_fields=["favorite_count"])
    return not bool(fav)


def update_session(user, book, duration_seconds=0, progress=0.0, finished=False):
    """更新当前阅读会话：同一本书未完成的会话继续累计时长与进度。"""
    now = timezone.now()
    session = (
        ReadingSession.objects.filter(user=user, book=book, finished=False)
        .order_by("-last_active")
        .first()
    )
    if session is None:
        session = ReadingSession.objects.create(user=user, book=book, started_at=now, last_active=now)
    session.duration_seconds += max(0, int(duration_seconds or 0))
    session.last_active = now
    session.progress = max(session.progress, min(100.0, float(progress or 0)))
    if finished or session.progress >= 99.5:
        session.finished = True
        session.progress = 100.0
    session.save()
    if finished or session.finished:
        if not book.events.filter(user=user, event_type="read_finish").exists():
            book.finish_count += 1
    if book.read_count == 0:
        book.read_count = ReadingSession.objects.filter(book=book).values("user").distinct().count()
    book.read_count = ReadingSession.objects.filter(book=book).values("user").distinct().count()
    book.save(update_fields=["read_count", "finish_count"])
    return session


def log_view(user, book, meta=None):
    record_event(user, "view", book=book, meta=meta)
    book.view_count += 1
    book.save(update_fields=["view_count"])


def log_click(user, book, meta=None):
    record_event(user, "click", book=book, meta=meta)
    book.click_count += 1
    book.save(update_fields=["click_count"])


def log_read_progress(user, book, progress, duration_seconds, finished=False):
    record_event(
        user,
        "read_progress",
        book=book,
        duration_seconds=duration_seconds,
        progress=progress,
    )
    if finished:
        record_event(user, "read_finish", book=book, progress=100)
    return update_session(user, book, duration_seconds, progress, finished)


def refresh_all_book_stats():
    """批量重算图书统计（用于数据导入/模拟后校正）。"""
    from library.models import Book
    from django.db.models import Sum

    for book in Book.objects.all():
        agg = book.ratings.aggregate(avg=Avg("score"), cnt=Count("id"))
        book.rating_avg = round(agg["avg"] or 0.0, 2)
        book.rating_count = agg["cnt"] or 0
        ev = book.events.values("event_type").annotate(c=Count("id"))
        counts = {e["event_type"]: e["c"] for e in ev}
        book.view_count = counts.get("view", 0)
        book.click_count = counts.get("click", 0)
        book.favorite_count = book.favorites.count()
        book.read_count = ReadingSession.objects.filter(book=book).values("user").distinct().count()
        book.finish_count = len(
            ReadingEvent.objects.filter(book=book, event_type="read_finish").values("user").distinct()
        )
        book.save(
            update_fields=[
                "rating_avg", "rating_count", "view_count", "click_count",
                "favorite_count", "read_count", "finish_count",
            ]
        )
