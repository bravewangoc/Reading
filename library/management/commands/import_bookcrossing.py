"""导入 Book-Crossing 公开图书评分数据集（BX-CSV-Dump）。

使用步骤：
1. 下载 BX-CSV-Dump.zip 并解压，得到 BX-Books.csv、BX-Book-Ratings.csv、BX-Users.csv；
2. python manage.py import_bookcrossing --dir <解压目录> --max-books 200 --min-ratings 5

说明：数据规模较大，命令只导入评分次数最多的若干本书及其评分，避免全量导入过慢。
"""
import csv
import os
import random
from collections import Counter
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Avg, Count
from django.utils import timezone

from behavior.models import Rating, ReadingEvent, ReadingSession
from library.models import Book, BookChapter, Category, Tag
from library.management.commands.seed_demo import make_chapters


class Command(BaseCommand):
    help = "导入 Book-Crossing 图书评分数据集子集"

    def add_arguments(self, parser):
        parser.add_argument("--dir", required=True, help="BX-CSV-Dump 解压目录")
        parser.add_argument("--max-books", type=int, default=200)
        parser.add_argument("--min-ratings", type=int, default=5)
        parser.add_argument("--category", default="BookCrossing")

    @transaction.atomic
    def handle(self, *args, **options):
        d = options["dir"]
        books_csv = os.path.join(d, "BX-Books.csv")
        ratings_csv = os.path.join(d, "BX-Book-Ratings.csv")
        if not os.path.exists(books_csv) or not os.path.exists(ratings_csv):
            raise CommandError("目录下未找到 BX-Books.csv / BX-Book-Ratings.csv")

        rng = random.Random(2026)
        # 1) 统计评分次数，选出热门图书
        counts = Counter()
        try:
            with open(ratings_csv, "r", encoding="latin-1", errors="ignore") as f:
                reader = csv.DictReader(f, delimiter=";", quotechar='"')
                for row in reader:
                    isbn = (row.get("ISBN") or "").strip()
                    if isbn:
                        counts[isbn] += 1
        except Exception as e:
            raise CommandError(f"读取评分文件失败：{e}")

        top = [isbn for isbn, c in counts.most_common() if c >= options["min_ratings"]][: options["max_books"]]
        top_set = set(top)

        # 2) 读取图书信息
        book_rows = {}
        try:
            with open(books_csv, "r", encoding="latin-1", errors="ignore") as f:
                reader = csv.DictReader(f, delimiter=";", quotechar='"')
                for row in reader:
                    isbn = (row.get("ISBN") or "").strip()
                    if isbn in top_set:
                        book_rows[isbn] = row
        except Exception as e:
            raise CommandError(f"读取图书文件失败：{e}")

        selected = [isbn for isbn in top if isbn in book_rows]
        if not selected:
            raise CommandError("没有符合条件的图书（可调低 --min-ratings）")

        # 3) 建立分类、标签与图书
        category, _ = Category.objects.get_or_create(
            name=options["category"],
            defaults={"slug": "bookcrossing", "description": "Book-Crossing 公开评分数据集图书"},
        )
        tag_en, _ = Tag.objects.get_or_create(name="英文原版", defaults={"slug": "english"})
        book_map = {}
        for isbn in selected:
            row = book_rows[isbn]
            title = (row.get("Book-Title") or isbn).strip()[:120]
            author = (row.get("Book-Author") or "Unknown").strip()[:80]
            publisher = (row.get("Publisher") or "").strip()[:80]
            year = (row.get("Year-Of-Publication") or "").strip()
            try:
                year = int(year) if year.isdigit() and int(year) > 1800 else None
            except ValueError:
                year = None
            hook = f"来自 Book-Crossing 公开数据集的英文图书（评分 {counts[isbn]} 次）"
            bk = Book.objects.create(
                title=title, author=author, publisher=publisher, publish_year=year,
                isbn=isbn, category=category, source="bookcrossing",
                description=f"{title}，作者 {author}。{hook}。",
            )
            bk.tags.add(tag_en)
            for order, (t, content) in enumerate(make_chapters(bk, "BookCrossing", ["英文原版", "跨文化阅读"], hook), start=1):
                BookChapter.objects.create(book=bk, order=order, title=t, content=content)
            book_map[isbn] = bk

        # 4) 导入评分并生成模拟阅读会话/行为
        User = get_user_model()
        now = timezone.now()
        users = {}
        n_ratings = 0
        events = []
        sessions = []
        try:
            with open(ratings_csv, "r", encoding="latin-1", errors="ignore") as f:
                reader = csv.DictReader(f, delimiter=";", quotechar='"')
                for row in reader:
                    isbn = (row.get("ISBN") or "").strip()
                    if isbn not in book_map:
                        continue
                    uid = (row.get("User-ID") or "").strip()
                    if not uid:
                        continue
                    try:
                        score = int(row.get("Book-Rating") or 0)
                    except ValueError:
                        continue
                    if score <= 0:
                        continue  # 0 表示隐式反馈，这里只导入显式评分
                    user = users.get(uid)
                    if user is None:
                        user, _ = User.objects.get_or_create(
                            username=f"bx_{uid}",
                            defaults={"role": "reader", "nickname": f"BX读者{uid}"},
                        )
                        if user._state.adding is False and not user.has_usable_password():
                            user.set_unusable_password()
                            user.save()
                        user.preferred_categories.add(category)
                        users[uid] = user
                    bk = book_map[isbn]
                    ts = now - timedelta(days=rng.randint(0, 60), hours=rng.randint(0, 23), minutes=rng.randint(0, 59))
                    if Rating.objects.filter(user=user, book=bk).exists():
                        continue
                    score5 = min(5, max(1, round(score / 2)))
                    Rating.objects.create(user=user, book=bk, score=score5, created_at=ts)
                    events.append(ReadingEvent(user=user, book=bk, event_type="rate", created_at=ts,
                                               meta={"score": score}))
                    # 高分 → 更完整的会话；低分 → 浅度阅读
                    if score5 >= 4:
                        duration, progress, finished = rng.randint(25 * 60, 70 * 60), rng.randint(75, 100), score5 >= 5
                    elif score5 == 3:
                        duration, progress, finished = rng.randint(10 * 60, 25 * 60), rng.randint(35, 65), False
                    else:
                        duration, progress, finished = rng.randint(2 * 60, 10 * 60), rng.randint(5, 30), False
                    if finished:
                        progress = 100
                    events.append(ReadingEvent(user=user, book=bk, event_type="read_progress",
                                               duration_seconds=duration, progress=progress, created_at=ts))
                    if finished:
                        events.append(ReadingEvent(user=user, book=bk, event_type="read_finish", progress=100,
                                                   created_at=ts + timedelta(seconds=duration)))
                    sessions.append(ReadingSession(
                        user=user, book=bk, started_at=ts, last_active=ts + timedelta(seconds=duration),
                        duration_seconds=duration, progress=float(progress), finished=finished,
                    ))
                    n_ratings += 1
        except Exception as e:
            raise CommandError(f"导入评分失败：{e}")

        ReadingEvent.objects.bulk_create(events, batch_size=2000)
        ReadingSession.objects.bulk_create(sessions, batch_size=1000)

        # 5) 统计校正
        ratings_agg = {r["book_id"]: r for r in Rating.objects.values("book_id").annotate(avg=Avg("score"), cnt=Count("id"))}
        for bk in book_map.values():
            r = ratings_agg.get(bk.id)
            bk.rating_avg = round(r["avg"], 2) if r else 0.0
            bk.rating_count = r["cnt"] if r else 0
            bk.read_count = ReadingSession.objects.filter(book=bk).values("user").distinct().count()
            bk.finish_count = ReadingSession.objects.filter(book=bk, finished=True).count()
            bk.save(update_fields=["rating_avg", "rating_count", "read_count", "finish_count"])

        self.stdout.write(self.style.SUCCESS(
            f"导入 Book-Crossing 完成：图书 {len(book_map)} 本，读者 {len(users)} 名，评分 {n_ratings} 条"
        ))
