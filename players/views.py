from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import NameForm
from .services import consume_stale_notice, create_player, get_player, player_required


def _safe_next(request):
    """Only allow redirects back to OUR site (blocks open-redirect tricks)."""
    nxt = request.POST.get("next") or request.GET.get("next") or ""
    if nxt and url_has_allowed_host_and_scheme(
        nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return nxt
    return ""


def welcome(request):
    player = get_player(request)
    consume_stale_notice(request)
    next_url = _safe_next(request)

    if player:  # already has a profile -> no second profile, no spam
        return redirect(next_url or "dashboard")

    form = NameForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        new_player = create_player(request, form.cleaned_data["name"])
        messages.success(request, f"Welcome, {new_player.name}! Your profile is ready.")
        return redirect(next_url or "dashboard")

    return render(request, "players/welcome.html", {"form": form, "next": next_url})


@player_required
def profile(request):
    return render(request, "players/profile.html", {"rename_form": NameForm(initial={"name": request.player.name})})


@require_POST
@player_required
def rename(request):
    form = NameForm(request.POST)
    if form.is_valid():
        request.player.name = form.cleaned_data["name"]
        request.player.save(update_fields=["name"])
        messages.success(request, "Name updated.")
    else:
        messages.error(request, form.errors["name"][0])
    return redirect("profile")


@require_POST
@player_required
def reset_progress(request):
    if request.POST.get("confirm") != "yes":
        messages.error(request, "Tick the box to confirm. Resetting can't be undone.")
    else:
        request.player.reset_progress()
        messages.success(request, "Progress reset. Fresh start!")
    return redirect("profile")
