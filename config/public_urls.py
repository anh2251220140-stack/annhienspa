from django.urls import include, path

from core.views import GuestFrontendView, PUBLIC_PAGES


GUEST_PATH = "_spa_guest/"


# Both URL configurations use the same frontend routes and template link names.
urlpatterns = [
    path("accounts/", include("accounts.urls")),
    path("", include("core.urls")),
    *[
        path(GUEST_PATH + page, GuestFrontendView.as_view(template_name=f"pages/{page}"))
        for page in sorted(PUBLIC_PAGES)
    ],
]
