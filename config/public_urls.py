from django.urls import include, path


# Both URL configurations use the same frontend routes and template link names.
urlpatterns = [
    path("accounts/", include("accounts.urls")),
    path("", include("core.urls")),
]
