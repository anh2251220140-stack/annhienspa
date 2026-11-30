import os


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

if (os.getenv("VERCEL") == "1" and os.getenv("VERCEL_ENV") == "production"
        and os.getenv("DJANGO_BLOB_MEDIA_ENABLED", "true").lower() == "true"
        and os.getenv("PUBLIC_CATALOG_BLOB_ENABLED", "true").lower() == "true"):
    import asyncio
    import logging
    from threading import Lock
    from core.pages import GUEST_PATH

    django_app = None
    django_lock = Lock()
    logger = logging.getLogger(__name__)

    def load_django():
        global django_app
        with django_lock:
            if django_app is None:
                from django.core.asgi import get_asgi_application

                django_app = get_asgi_application()
        return django_app

    async def application(scope, receive, send):
        if scope.get("path", "").startswith(GUEST_PATH):
            try:
                from core.public_guest import eligible_page, render_guest

                page = eligible_page(scope)
                if page is not None:
                    headers, body = await asyncio.to_thread(render_guest, page)
            except Exception:
                logger.warning("Public catalog renderer unavailable. Falling back to Django.")
            else:
                if page is not None:
                    await send({"type": "http.response.start", "status": 200, "headers": headers})
                    await send({"type": "http.response.body", "body": body if scope["method"] == "GET" else b""})
                    return
        django = django_app or await asyncio.to_thread(load_django)
        await django(scope, receive, send)
else:
    from django.core.asgi import get_asgi_application

    application = get_asgi_application()
