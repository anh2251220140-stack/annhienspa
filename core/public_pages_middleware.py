from django.conf import settings

from config.public_urls import GUEST_PATH
from .views import PUBLIC_PAGES


PUBLIC_PAGE_PATHS = {"/"} | {
    prefix + page for prefix in ("/", f"/{GUEST_PATH}") for page in PUBLIC_PAGES
}


def public_pages_middleware(get_response):
    """Resolve guest pages without importing unrelated API dependencies."""

    def middleware(request):
        if (request.method in {"GET", "HEAD"}
                and request.path_info in PUBLIC_PAGE_PATHS
                and settings.SESSION_COOKIE_NAME not in request.COOKIES):
            request.urlconf = "config.public_urls"
        return get_response(request)

    return middleware
