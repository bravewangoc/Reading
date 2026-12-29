from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from behavior import services as behavior_services
from behavior.models import Favorite, Rating, ReadingEvent, ReadingSession
from recommend import services as rec_services
from .models import Book, BookChapter, Category, Tag


def _recommend_context(request, n=8):
    if request.user.is_authenticated:
        return rec_services.recommend_books(request.user, n=n)
    return []


def home(request):
    recs = _recommend_context(request, n=8)
    books = rec_services.popular_books(10)
    categories = Category.objects.all()
    stats = {
        "books": Book.objects.count(),
        "categories": Category.objects.count(),
        "readers": get_user_model().objects.filter(role="reader", is_staff=False).count(),
        "events": ReadingEvent.objects.count(),
    }
    continue_reading = []
    if request.user.is_authenticated:
        continue_reading = list(
            ReadingSession.objects.filter(user=request.user, finished=False)
            .select_related("book", "book__category")
            .order_by("-last_active")[:3]
        )
    return render(
        request,
        "library/home.html",
        {
            "recommendations": recs,
            "popular": books,
            "categories": categories,
            "stats": stats,
            "continue_reading": continue_reading,
            "active": "home",
        },
    )


def book_list(request):
    q = request.GET.get("q", "").strip()
    cat_slug = request.GET.get("category", "").strip()
    tag_slug = request.GET.get("tag", "").strip()
    sort = request.GET.get("sort", "popular")

    qs = Book.objects.select_related("category").prefetch_related("tags")
    if q:
        qs = qs.filter(
            Q(title__icontains=q)
            | Q(author__icontains=q)
            | Q(description__icontains=q)
            | Q(tags__name__icontains=q)
        ).distinct()
        if request.user.is_authenticated:
            behavior_services.record_event(request.user, "search", meta={"q": q})
    category = None
    if cat_slug:
        category = Category.objects.filter(slug=cat_slug).first()
        if category:
            qs = qs.filter(category=category)
    tag = None
    if tag_slug:
        tag = Tag.objects.filter(slug=tag_slug).first()
        if tag:
            qs = qs.filter(tags=tag)
    if sort == "rating":
        qs = qs.order_by("-rating_avg", "-rating_count")
    elif sort == "new":
        qs = qs.order_by("-publish_year", "-id")
    elif sort == "title":
        qs = qs.order_by("title")
    else:
        qs = qs.order_by("-favorite_count", "-read_count", "-view_count")

    paginator = Paginator(qs, 12)
    page = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "library/book_list.html",
        {
            "page": page,
            "categories": Category.objects.all(),
            "tags": Tag.objects.all()[:24],
            "q": q,
            "category": category,
            "tag": tag,
            "sort": sort,
            "active": "books",
        },
    )


def book_open(request, pk):
    """列表点击入口：记录点击行为后跳转详情（可带 src 推荐来源）。"""
    book = get_object_or_404(Book, pk=pk)
    if request.user.is_authenticated:
        behavior_services.log_click(request.user, book, meta={"src": request.GET.get("src", "")})
    return redirect("library:book_detail", pk=pk)


def book_detail(request, pk):
    book = get_object_or_404(
        Book.objects.select_related("category").prefetch_related("tags"), pk=pk
    )
    if request.user.is_authenticated:
        behavior_services.log_view(request.user, book, meta={"src": request.GET.get("src", "")})
    similar = rec_services.similar_books_for(book, n=6)
    recs = _recommend_context(request, n=4)
    rating = None
    is_favorite = False
    if request.user.is_authenticated:
        rating = Rating.objects.filter(user=request.user, book=book).first()
        is_favorite = Favorite.objects.filter(user=request.user, book=book).exists()
    return render(
        request,
        "library/book_detail.html",
        {
            "book": book,
            "chapters": book.chapters.all(),
            "similar": similar,
            "recommendations": recs,
            "my_rating": rating.score if rating else 0,
            "is_favorite": is_favorite,
        },
    )


@login_required
@require_POST
def toggle_favorite(request, pk):
    book = get_object_or_404(Book, pk=pk)
    added = behavior_services.toggle_favorite(request.user, book)
    messages.success(request, "已加入书架" if added else "已取消收藏")
    return redirect(request.POST.get("next") or reverse("library:book_detail", args=[pk]))


@login_required
@require_POST
def rate_book(request, pk):
    book = get_object_or_404(Book, pk=pk)
    try:
        score = int(request.POST.get("score", 5))
    except (TypeError, ValueError):
        score = 5
    behavior_services.record_rating(request.user, book, score)
    messages.success(request, f"已评分：{score} 星")
    return redirect(reverse("library:book_detail", args=[pk]))


@ensure_csrf_cookie
def read_book(request, pk):
    book = get_object_or_404(
        Book.objects.select_related("category").prefetch_related("tags"), pk=pk
    )
    chapters = list(book.chapters.all())
    if not chapters:
        raise Http404("该书暂无可阅读章节")
    try:
        chapter_order = int(request.GET.get("chapter", chapters[0].order))
    except ValueError:
        chapter_order = chapters[0].order
    chapter = next((c for c in chapters if c.order == chapter_order), chapters[0])
    if request.user.is_authenticated:
        behavior_services.record_event(request.user, "read_start", book=book, meta={"chapter": chapter.order})
    idx = chapters.index(chapter)
    progress_pct = round(idx / len(chapters) * 100, 1)
    if request.user.is_authenticated:
        sess = (
            ReadingSession.objects.filter(user=request.user, book=book)
            .order_by("-last_active")
            .first()
        )
        if sess:
            progress_pct = max(progress_pct, sess.progress)
    return render(
        request,
        "library/read.html",
        {
            "book": book,
            "chapters": chapters,
            "chapter": chapter,
            "chapter_index": idx,
            "prev_chapter": chapters[idx - 1] if idx > 0 else None,
            "next_chapter": chapters[idx + 1] if idx + 1 < len(chapters) else None,
            "total_chapters": len(chapters),
            "progress_pct": progress_pct,
        },
    )


@login_required
def my_shelf(request):
    favorites = list(
        Favorite.objects.filter(user=request.user)
        .select_related("book", "book__category")
        .order_by("-created_at")
    )
    ratings = list(
        Rating.objects.filter(user=request.user)
        .select_related("book", "book__category")
        .order_by("-updated_at")
    )
    sessions = list(
        ReadingSession.objects.filter(user=request.user)
        .select_related("book", "book__category")
        .order_by("-last_active")[:20]
    )
    return render(
        request,
        "library/shelf.html",
        {"favorites": favorites, "ratings": ratings, "sessions": sessions, "active": "shelf"},
    )


@login_required
def recommendations(request):
    items = rec_services.recommend_books(request.user, n=20)
    # 记录推荐曝光（用于后续推荐配比分析）
    try:
        from recommend.models import RecommendationLog

        RecommendationLog.objects.bulk_create(
            [
                RecommendationLog(
                    user=request.user,
                    book=i["book"],
                    score=i["score"],
                    reason=i["reason"],
                )
                for i in items
            ]
        )
    except Exception:
        pass
    return render(
        request,
        "library/recommendations.html",
        {"items": items, "active": "recommend"},
    )
