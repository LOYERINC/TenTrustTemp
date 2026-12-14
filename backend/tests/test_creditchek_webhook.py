import base64
import hashlib
import hmac
import json
import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from config import Settings, settings
from verification import api
from verification.crypto import Vault


PATH = "/api/v1/webhooks/creditchek"
BODY = json.dumps({"event": "sdk.test", "data": {"bvn": "12345678901"}},
                  separators=(",", ":")).encode()


class CreditChekWebhookTests(unittest.TestCase):
    def setUp(self):
        self.patches = [
            patch.object(settings, "ENVIRONMENT", "demo"),
            patch.object(settings, "CREDITCHEK_TEST_MODE", True),
            patch.object(settings, "CREDITCHEK_WEBHOOK_ENABLED", True),
            patch.object(settings, "CREDITCHEK_SECRET_KEY", "test-secret"),
            patch.object(settings, "CREDITCHEK_LIVE_SECRET_KEY", "live-secret"),
            patch.object(settings, "CREDITCHEK_APP_WEBHOOK_SECRET", "whsec_" + "a" * 32),
            patch.object(settings, "ENCRYPTION_KEY", base64.b64encode(b"k" * 32).decode()),
            patch.object(settings, "HASH_PEPPER", "p" * 32),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)
        self.svc = MagicMock()
        self.svc.vault = Vault()
        self.svc.repo.store.request = AsyncMock()
        app = FastAPI()
        app.include_router(api.router)
        app.dependency_overrides[api.service] = lambda: self.svc
        self.client = TestClient(app)

    def signed_headers(self, body=BODY, secret="test-secret", timestamp=None):
        timestamp = timestamp or str(int(datetime.now(timezone.utc).timestamp()))
        delivery = "msg_test_123"
        signature = base64.b64encode(hmac.new(
            secret.encode(), delivery.encode() + b"." + timestamp.encode() + b"." + body,
            hashlib.sha256,
        ).digest()).decode()
        return {"webhook-id": delivery, "webhook-timestamp": timestamp,
                "webhook-signature": "v1," + signature}

    def test_signed_event_is_encrypted_and_idempotent(self):
        for _ in range(2):
            result = self.client.post(PATH, content=BODY, headers=self.signed_headers())
            self.assertEqual(result.status_code, 200)
        calls = self.svc.repo.store.request.await_args_list
        self.assertEqual(len(calls), 2)
        first = calls[0].kwargs["json"]
        second = calls[1].kwargs["json"]
        self.assertEqual(first["event_hash"], second["event_hash"])
        self.assertEqual(first["event_type"], "creditchek:sdk.test")
        self.assertNotIn("12345678901", str(calls))
        self.assertEqual(
            self.svc.vault.decrypt(first["raw_response_encrypted"],
                                   "webhook:" + first["event_hash"])["data"]["bvn"],
            "12345678901",
        )

    def test_rejects_tamper_expiry_and_incomplete_signature(self):
        bad = [
            (BODY + b" ", self.signed_headers()),
            (BODY, self.signed_headers(timestamp="1")),
            (BODY, {"webhook-id": "msg_test_123", "x-auth-signature": "test-secret"}),
            (BODY, {"x-auth-signature": "wrong"}),
        ]
        for body, headers in bad:
            with self.subTest(headers=headers):
                self.assertEqual(self.client.post(PATH, content=body,
                                                  headers=headers).status_code, 401)
        self.svc.repo.store.request.assert_not_awaited()

    def test_legacy_header_requires_matching_environment_key(self):
        self.assertEqual(self.client.post(PATH, content=BODY,
                                         headers={"x-auth-signature": "test-secret"}).status_code, 200)
        self.assertEqual(self.client.post(PATH, content=BODY,
                                         headers={"x-auth-signature": "whsec_" + "a" * 32}).status_code, 401)
        with patch.object(settings, "ENVIRONMENT", "production"), patch.object(
            settings, "CREDITCHEK_TEST_MODE", False
        ):
            self.assertEqual(self.client.post(PATH, content=BODY,
                                             headers={"x-auth-signature": "test-secret"}).status_code, 401)
            self.assertEqual(self.client.post(PATH, content=BODY,
                                             headers={"x-auth-signature": "live-secret"}).status_code, 200)
            self.assertEqual(self.client.post(PATH, content=BODY,
                                             headers={"x-auth-signature": "whsec_" + "a" * 32}).status_code, 200)

    def test_disabled_or_invalid_payload_never_reaches_storage(self):
        with patch.object(settings, "CREDITCHEK_WEBHOOK_ENABLED", False):
            self.assertEqual(self.client.post(PATH, content=BODY,
                                             headers=self.signed_headers()).status_code, 503)
        self.assertEqual(self.client.post(PATH, content=b"[]",
                                          headers=self.signed_headers(body=b"[]")).status_code, 400)
        self.svc.repo.store.request.assert_not_awaited()

    def test_app_webhook_secret_format_and_production_mode_are_checked(self):
        valid = Settings(_env_file=None, ENVIRONMENT="production",
                         CREDITCHEK_TEST_MODE=False,
                         CREDITCHEK_WEBHOOK_ENABLED=True,
                         CREDITCHEK_APP_WEBHOOK_SECRET="whsec_" + "a" * 32)
        self.assertEqual(len(valid.CREDITCHEK_APP_WEBHOOK_SECRET), 38)
        with self.assertRaises(ValueError):
            Settings(_env_file=None, CREDITCHEK_APP_WEBHOOK_SECRET="whsec_short")
        with self.assertRaises(ValueError):
            Settings(_env_file=None, ENVIRONMENT="production",
                     CREDITCHEK_TEST_MODE=True,
                     CREDITCHEK_WEBHOOK_ENABLED=True,
                     CREDITCHEK_APP_WEBHOOK_SECRET="whsec_" + "a" * 32)
