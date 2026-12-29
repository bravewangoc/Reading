from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render

from . import services


def staff_required(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied("仅管理员可访问数据分析")
        return view(request, *args, **kwargs)

    return wrapper


@staff_required
def dashboard(request):
    ctx = {
        "overview": services.overview(),
        "categories": services.category_distribution(),
        "trend": services.daily_trend(30),
        "hourly": services.hourly_distribution(),
        "completion": services.completion_buckets(),
        "top_books": services.top_books(10),
        "tags": services.tag_cloud(24),
        "clusters": services.user_clusters(k=4),
        "metrics": services.recommend_metrics(),
        "active": "dashboard",
    }
    return render(request, "analytics/dashboard.html", ctx)


@staff_required
def api_overview(request):
    return JsonResponse({"ok": True, "data": services.overview()})


@staff_required
def api_categories(request):
    return JsonResponse({"ok": True, "data": services.category_distribution()})


@staff_required
def api_trend(request):
    return JsonResponse({"ok": True, "data": services.daily_trend(30)})


@staff_required
def api_hourly(request):
    return JsonResponse({"ok": True, "data": services.hourly_distribution()})


@staff_required
def api_completion(request):
    return JsonResponse({"ok": True, "data": services.completion_buckets()})


@staff_required
def api_clusters(request):
    return JsonResponse({"ok": True, "data": services.user_clusters(k=4)})
