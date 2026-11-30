from django.urls import include, path

from core.pages import GUEST_PATH, PUBLIC_PAGES
from core.views import GuestFrontendView


# Both URL configurations use the same frontend routes and template link names.
urlpatterns = [
    path("accounts/", include("accounts.urls")),
    path("", include("core.urls")),
    *[
        path(GUEST_PATH.lstrip("/") + page, GuestFrontendView.as_view(template_name=f"pages/{page}"))
        for page in sorted(PUBLIC_PAGES)
    ],
]
