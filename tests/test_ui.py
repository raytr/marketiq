"""Integration checks for the public workspace and its Gradio queue contract."""

import os
import re
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from marketiq.config import Settings
from marketiq.ui import create_app


@patch.dict(os.environ, {"GRADIO_ANALYTICS_ENABLED": "False"}, clear=True)
class WorkspaceTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_public_settings_are_in_the_page(self):
        settings = Settings(
            _env_file=None,
            max_question_chars=900,
            openai_api_key="private-key",
            email_enabled=True,
            email_to="private@example.test",
        )
        with TestClient(create_app(settings)) as client:
            home = client.get("/")
            self.assertEqual(home.status_code, 200)
            self.assertIn('maxlength="900"', home.text)
            self.assertNotIn("private-key", home.text)
            self.assertNotIn("private@example.test", home.text)
            self.assertNotIn('class="email-notice" hidden', home.text)
            self.assertNotIn("{{", home.text)
            for path in ["style.css", "mark.svg", "app.js", "vendor/markdown-it.min.mjs"]:
                self.assertEqual(client.get("/workspace/" + path).status_code, 200)
            self.assertEqual(client.get("/workspace/.env").status_code, 404)

    async def test_missing_credentials_return_through_the_page_endpoint(self):
        with TestClient(create_app(Settings(_env_file=None))) as client:
            html = client.get("/").text
            self.assertIn('class="email-notice" hidden', html)
            endpoint = "/" + re.search('data-endpoint="([^"]+)"', html).group(1)
            ticket = client.post(endpoint, json={"data": ["Analyze TEST"]})
            self.assertEqual(ticket.status_code, 200)
            response = client.get(f"{endpoint}/{ticket.json()['event_id']}")
            self.assertIn("event: complete", response.text)
            self.assertIn("OPENAI_API_KEY", response.text)
            self.assertIn("TAVILY_API_KEY", response.text)
