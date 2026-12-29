from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from behavior.models import Favorite, Rating, ReadingEvent, ReadingSession
from recommend.services import user_profile
from .forms import RegisterForm


def register(request):
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("library:home")
    else:
        form = RegisterForm()
    return render(request, "accounts/register.html", {"form": form})


@login_required
def profile(request):
    user = request.user
    prof = user_profile(user)
    events = ReadingEvent.objects.filter(user=user).select_related("book")[:20]
    favs = Favorite.objects.filter(user=user).select_related("book", "book__category")[:12]
    ratings = Rating.objects.filter(user=user).select_related("book")[:12]
    sessions = ReadingSession.objects.filter(user=user).select_related("book")[:12]
    return render(
        request,
        "accounts/profile.html",
        {
            "profile": prof,
            "events": events,
            "favorites": favs,
            "ratings": ratings,
            "sessions": sessions,
            "preferred": list(user.preferred_categories.all()),
        },
    )
