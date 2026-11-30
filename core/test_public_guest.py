from datetime import datetime
import json
from unittest.mock import patch

from asgiref.sync import async_to_sync
from django.test import SimpleTestCase, override_settings

from .pages import GUEST_PATH, PUBLIC_PAGES
from .public_guest import PUBLIC_TIME_ZONE, _download, eligible_page, render_guest
from .public_snapshot import active_offers


class PublicGuestTests(SimpleTestCase):
    @override_settings(PUBLIC_CATALOG_CACHE_SECONDS=45)
    def test_renderer_keeps_the_existing_guest_html(self):
        instant = datetime(2026, 11, 30, 10, tzinfo=PUBLIC_TIME_ZONE)
        data = {name: [] for name in ("services", "products", "staff", "relations")}
        data["services"] = [{"id": 1, "name": "Thư giãn <An Nhiên>", "description": "Dịch vụ công khai"}]
        offers = {"expiringWithinDays": 3, "items": [
            {"startDate": "2026-11-30", "endDate": "2026-11-30", "code": "PUBLIC10", "discountType": "percent"},
            {"startDate": "2026-11-29", "endDate": "2026-11-29", "code": "EXPIRED"},
        ]}
        snapshot = data, active_offers(offers, instant.date().isoformat())
        with patch("core.catalog_data.public_catalog_snapshot", return_value=(snapshot, "blob")), \
                patch("core.public_guest._catalog", return_value=(data, offers)), \
                patch("core.public_guest.datetime", wraps=datetime) as clock:
            clock.now.return_value = instant
            for page in PUBLIC_PAGES:
                with self.subTest(page=page):
                    headers, body = async_to_sync(render_guest)(page)
                    response = self.client.get(GUEST_PATH + page)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(body, response.content)
                    self.assertNotIn(b"set-cookie", dict(headers))
                    self.assertNotIn(b"csrfmiddlewaretoken", body)

    def test_renderer_routes_exclude_signed_in_and_protected_requests(self):
        with patch.dict("os.environ", {"DJANGO_ALLOWED_HOSTS": "example.com"}):
            scope = {"type": "http", "method": "GET", "path": GUEST_PATH + "services.html",
                     "headers": [(b"host", b"example.com")]}
            self.assertEqual(eligible_page(scope), "services.html")
            for headers in (
                [(b"host", b"example.com"), (b"cookie", b"other=1"), (b"cookie", b"sessionid=test")],
                [(b"host", b"example.com"), (b"authorization", b"auth")],
                [(b"host", b"other.example")],
            ):
                self.assertIsNone(eligible_page({**scope, "headers": headers}))
            for path in (GUEST_PATH + "invoice.html", "/accounts/login/", "/api/billing/webhook/payos/"):
                self.assertIsNone(eligible_page({**scope, "path": path}))
            self.assertIsNone(eligible_page({**scope, "method": "POST"}))

    def test_catalog_download_uses_oidc_and_only_the_public_catalog_path(self):
        catalog = {name: [] for name in ("services", "products", "staff", "relations")}
        offers = {"expiringWithinDays": 3, "items": []}
        with patch.dict("os.environ", {"BLOB_STORE_ID": "store_Test123"}), \
                patch("core.public_guest.HTTPSConnection") as connection:
            response = connection.return_value.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.read.return_value = json.dumps([catalog, offers]).encode()
            self.assertEqual(_download("fixture"), (catalog, offers))
        connection.assert_called_once_with("test123.private.blob.vercel-storage.com", timeout=1.5)
        connection.return_value.request.assert_called_once_with(
            "GET", "/public-catalog/v1/current.json", headers={"Authorization": "Bearer fixture"},
        )
