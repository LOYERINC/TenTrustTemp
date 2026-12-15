import unittest
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from routers.health import router


class DatabaseReadinessTests(unittest.TestCase):
    def test_ready_requires_real_database_query_without_exposing_rows(self):
        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)
        with patch('routers.health.SupabaseStore') as store:
            store.return_value.request = AsyncMock(return_value=[{'id': 'private'}])
            response = client.get('/api/ready')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {'ready': True, 'database': 'connected'})
            store.return_value.request.assert_awaited_once_with(
                'GET', 'screening_requests', params={'select': 'id', 'limit': '1'}
            )
            store.return_value.request.side_effect = HTTPException(503, 'Database unavailable')
            self.assertEqual(client.get('/api/ready').status_code, 503)


if __name__ == '__main__':
    unittest.main()
