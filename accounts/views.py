import logging

from django.contrib.auth.views import LoginView, LogoutView

from .forms import StyledAuthenticationForm

logger = logging.getLogger("accounts")


class DocSpaceLoginView(LoginView):
    """Session-based login view redirecting authenticated users to dashboard."""

    template_name = "accounts/login.html"
    authentication_form = StyledAuthenticationForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        logger.info("User signed in: %s", self.request.user.get_username())
        return response


class DocSpaceLogoutView(LogoutView):
    """POST-only logout view."""

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        username = request.user.get_username() if request.user.is_authenticated else ""
        response = super().post(request, *args, **kwargs)
        if username:
            logger.info("User signed out: %s", username)
        return response
