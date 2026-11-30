"""Render guest HTML on Vercel without starting the Django application."""
from asyncio import gather, to_thread
from datetime import datetime, timedelta, time, timezone
from functools import cache
from http.client import HTTPSConnection
from os import getenv
from pathlib import Path
import re
from threading import Lock
from time import monotonic

from django.http.cookie import parse_cookie
from django.http.request import split_domain_port, validate_host

from .pages import GUEST_PATH, PUBLIC_PAGES
from .public_snapshot import MAX_BYTES, PATH, active_offers, page_offers, parse_snapshot


PUBLIC_TIME_ZONE = timezone(timedelta(hours=7))
TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
TAG_LIBRARY = "core.public_template_tags"
_snapshot_lock = Lock()
_snapshot = None
_cached_until = 0.0


def eligible_page(scope):
    if scope["type"] != "http" or scope["method"] not in {"GET", "HEAD"}:
        return None
    path = scope["path"]
    if not path.startswith(GUEST_PATH):
        return None
    page = path[len(GUEST_PATH):]
    if page not in PUBLIC_PAGES:
        return None
    headers = scope["headers"]
    if any(name == b"authorization" or (
        name == b"cookie" and "sessionid" in parse_cookie(value.decode("latin1"))
    ) for name, value in headers):
        return None
    host = next((value.decode("latin1") for name, value in headers if name == b"host"), "")
    allowed = getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]").split(",")
    domain, _ = split_domain_port(host)
    return page if domain and validate_host(domain, allowed) else None


def _download(token):
    token = token or getenv("VERCEL_OIDC_TOKEN", "").strip()
    store_id = getenv("BLOB_STORE_ID", "").strip().removeprefix("store_")
    if not token or not re.fullmatch(r"[A-Za-z0-9-]{1,63}", store_id):
        raise ValueError("Vercel Blob OIDC configuration unavailable.")
    host = f"{store_id.lower()}.private.blob.vercel-storage.com"
    connection = HTTPSConnection(host, timeout=1.5)
    try:
        connection.request("GET", "/" + PATH, headers={"Authorization": "Bearer " + token})
        with connection.getresponse() as response:
            if response.status != 200:
                raise OSError("Vercel Blob catalog unavailable.")
            return parse_snapshot(response.read(MAX_BYTES + 1))
    finally:
        connection.close()


def _catalog(token):
    global _snapshot, _cached_until
    with _snapshot_lock:
        if monotonic() < _cached_until:
            if _snapshot is None:
                raise OSError("Vercel Blob catalog unavailable.")
            return _snapshot
        try:
            _snapshot = _download(token)
        except (OSError, ValueError):
            _snapshot = None
            _cached_until = monotonic() + 3
            raise
        _cached_until = monotonic() + 45
        return _snapshot


@cache
def _engine():
    from django.template import Engine

    return Engine(dirs=[str(TEMPLATES)], builtins=[TAG_LIBRARY], libraries={"static": TAG_LIBRARY})


def _template(page):
    return _engine().get_template("pages/" + page)


async def render_guest(page, token=""):
    # The first Blob request can proceed while Django's template library loads.
    started = datetime.now(PUBLIC_TIME_ZONE)
    snapshot, template = await gather(to_thread(_catalog, token), to_thread(_template, page))
    return await to_thread(_render, page, snapshot, template, started)


def _render(page, snapshot, template, started):
    from django.template import Context

    catalog, offers = snapshot
    context = Context({
        "auth_ui": None,
        "disable_logout_form": True,
        "live_catalog": catalog,
        "live_promotions": page_offers(active_offers(offers, started.date().isoformat()), page),
    }, use_l10n=False, use_tz=False)
    body = template.render(context).encode("utf-8")
    midnight = datetime.combine(started.date() + timedelta(days=1), time.min, PUBLIC_TIME_ZONE)
    remaining = max(0, int((midnight - datetime.now(PUBLIC_TIME_ZONE)).total_seconds()))
    fresh = min(45, remaining)
    stale = min(600, remaining - fresh)
    headers = [
        (b"content-type", b"text/html; charset=utf-8"),
        (b"content-length", str(len(body)).encode()),
        (b"cache-control", b"private, no-store"),
        (b"server-timing", b'public-catalog-source;desc="blob", guest-renderer;desc="standalone"'),
        (b"x-frame-options", b"DENY"),
        (b"x-content-type-options", b"nosniff"),
        (b"referrer-policy", b"same-origin"),
        (b"cross-origin-opener-policy", b"same-origin"),
    ]
    if remaining:
        headers.append((b"vercel-cdn-cache-control", f"public, s-maxage={fresh}, stale-while-revalidate={stale}".encode()))
    return headers, body
