"""Sign-in, sign-out and invite sign-up."""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from ..forms import (
    InviteSignupForm,
    LearningLoginForm,
)
from ..models import (
    LearningInvite,
)


class LearningLoginView(LoginView):
    template_name = "learning/login.html"
    authentication_form = LearningLoginForm
    redirect_authenticated_user = True

    def get_success_url(self) -> str:
        return str(reverse("learning:vault"))

    def form_valid(self, form):
        remember = form.cleaned_data.get("remember_me")
        if remember:
            self.request.session.set_expiry(1209600)  # 2 weeks
        else:
            self.request.session.set_expiry(0)
        return super().form_valid(form)


class LearningLogoutView(LogoutView):
    next_page = reverse_lazy("learning:vault")


@require_http_methods(["GET", "POST"])
def join(request, token: str):
    """Accept invite and create account."""
    invite = get_object_or_404(LearningInvite, token=token)
    if not invite.is_valid:
        return render(
            request,
            "learning/join_invalid.html",
            {"invite": invite},
            status=400,
        )

    if request.method == "POST":
        form = InviteSignupForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.email = invite.email
            user.save()
            invite.used_at = timezone.now()
            invite.used_by = user
            invite.save(update_fields=["used_at", "used_by"])
            login(request, user, backend="home.auth_backends.CaseInsensitiveModelBackend")
            messages.success(request, "Welcome! Your learning vault is ready.")
            return redirect("learning:vault")
    else:
        form = InviteSignupForm(initial={"email": invite.email})

    return render(request, "learning/join.html", {"form": form, "invite": invite})
