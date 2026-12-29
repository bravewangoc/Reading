import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from library.models import Book
from . import services


@login_required
@require_POST
def api_reading_progress(request):
    """阅读进度/时长上报（前端定时心跳与离开页面时调用）。"""
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "error": "invalid json"}, status=400)
    book_id = payload.get("book_id")
    book = get_object_or_404(Book, pk=book_id)
    progress = float(payload.get("progress") or 0)
    duration = payload.get("duration_seconds") or 0
    finished = bool(payload.get("finished"))
    session = services.log_read_progress(request.user, book, progress, duration, finished)
    return JsonResponse(
        {
            "ok": True,
            "progress": session.progress,
            "finished": session.finished,
            "duration_seconds": session.duration_seconds,
        }
    )


@login_required
@require_POST
def api_event(request):
    """通用行为上报：category_jump 等轻量事件。"""
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "error": "invalid json"}, status=400)
    etype = payload.get("event_type", "")
    if etype not in ("category_jump", "click", "view"):
        return JsonResponse({"ok": False, "error": "unsupported event"}, status=400)
    book = Book.objects.filter(pk=payload.get("book_id")).first()
    services.record_event(
        request.user, etype, book=book, duration_seconds=payload.get("duration_seconds", 0),
        meta=payload.get("meta") or {},
    )
    return JsonResponse({"ok": True})
