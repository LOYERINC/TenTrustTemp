import unittest
from unittest.mock import patch

import httpx
from fastapi import HTTPException

from config import settings
from verification.creditchek_widget import CreditChekWidget


SESSION = "412275c7-5be5-433a-873d-3dd32d6b9ff2"
WIDGET = "6b2023d82e59c880eba9eda5"


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return self.response


def response(payload, status=200):
    return httpx.Response(status, json=payload, request=httpx.Request("GET", "https://api.creditchek.africa"))


class CreditChekWidgetTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.mode = [
            patch.object(settings, "ENVIRONMENT", "demo"),
            patch.object(settings, "CREDITCHEK_TEST_MODE", True),
            patch.object(settings, "CREDITCHEK_TEST_WIDGET_ID", WIDGET),
            patch.object(settings, "CREDITCHEK_BASE_URL", "https://api.creditchek.africa/v1"),
            patch.object(settings, "CREDITCHEK_SECRET_KEY", "test-secret"),
        ]
        for item in self.mode:
            item.start()
            self.addCleanup(item.stop)

    async def test_creates_session_with_secret_only_on_server(self):
        fake = FakeClient(response({"success": True, "data": {
            "sessionId": SESSION, "publicKey": "test-public", "status": "active",
            "services": {"bvn": {"status": "pending"}, "liveness": {"status": "pending"}},
        }}))
        with patch("verification.creditchek_widget.httpx.AsyncClient", return_value=fake):
            result = await CreditChekWidget().create_session()
        self.assertEqual(result["services"], {"bvn": "pending", "liveness": "pending"})
        self.assertEqual(fake.calls[0][2]["json"], {"widgetId": WIDGET})
        self.assertEqual(fake.calls[0][2]["headers"]["token"], "test-secret")
        self.assertNotIn("test-secret", str(result))

    async def test_rejects_unsupported_income_module(self):
        fake = FakeClient(response({"success": True, "data": {
            "sessionId": SESSION, "publicKey": "test-public", "status": "active",
            "services": {"bvn": {"status": "pending"}, "income": {"status": "pending"}},
        }}))
        with patch("verification.creditchek_widget.httpx.AsyncClient", return_value=fake):
            with self.assertRaises(HTTPException) as caught:
                await CreditChekWidget().create_session()
        self.assertEqual(caught.exception.status_code, 502)

    async def test_get_session_requires_matching_id_and_all_completed(self):
        fake = FakeClient(response({"success": True, "data": {
            "sessionId": SESSION, "status": "completed",
            "services": {"bvn": {"status": "completed"}, "liveness": {"status": "completed"}},
        }}))
        with patch("verification.creditchek_widget.httpx.AsyncClient", return_value=fake):
            result = await CreditChekWidget().get_session(SESSION)
        self.assertTrue(result["verified"])
        self.assertEqual(fake.calls[0][0], "GET")

    async def test_production_does_not_use_test_key_or_test_widget(self):
        with patch.object(settings, "ENVIRONMENT", "production"), patch.object(
            settings, "CREDITCHEK_TEST_MODE", False
        ):
            self.assertFalse(settings.creditchek_widget_ready)
            with self.assertRaises(HTTPException) as caught:
                await CreditChekWidget().create_session()
        self.assertEqual(caught.exception.status_code, 503)
