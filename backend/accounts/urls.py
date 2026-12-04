from django.urls import path

from .views import CurrentUserView, LoginView, LogoutView, RegisterView , CsrfView

urlpatterns = [
    path("csrf/", CsrfView.as_view(), name="csrf"),

    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("me/", CurrentUserView.as_view(), name="current-user"),
    path("logout/", LogoutView.as_view(), name="logout"),
]
