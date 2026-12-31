from django.urls import path

from .views import DocSpaceLoginView, DocSpaceLogoutView

app_name = "accounts"

urlpatterns = [
    path("login/", DocSpaceLoginView.as_view(), name="login"),
    path("logout/", DocSpaceLogoutView.as_view(), name="logout"),
]
