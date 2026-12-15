import unittest
from unittest.mock import patch

from config import settings
from services.supabase_keys import service_headers


class SupabaseKeyHeadersTest(unittest.TestCase):
    def test_secret_key_is_sent_only_as_apikey(self):
        with patch.object(settings, "SUPABASE_SERVICE_ROLE_KEY", "sb_secret_example"):
            self.assertEqual(service_headers(), {"apikey": "sb_secret_example"})

    def test_legacy_key_keeps_bearer_header(self):
        with patch.object(settings, "SUPABASE_SERVICE_ROLE_KEY", "legacy.jwt.key"):
            self.assertEqual(
                service_headers(),
                {"apikey": "legacy.jwt.key", "Authorization": "Bearer legacy.jwt.key"},
            )
