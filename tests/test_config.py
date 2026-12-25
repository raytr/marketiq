import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pydantic import ValidationError

from marketiq.config import Settings


@patch.dict(os.environ, clear=True)
class SettingsTests(unittest.TestCase):
    def test_template_covers_settings_and_has_no_credentials(self):
        template = Path(__file__).resolve().parents[1] / "env_example"
        keys = {
            line.split("=", 1)[0].lower()
            for line in template.read_text().splitlines()
            if line and not line.startswith("#")
        }
        self.assertEqual(keys, set(Settings.model_fields))
        settings = Settings(_env_file=template)
        self.assertEqual(settings, Settings(_env_file=None))
        self.assertEqual(settings.missing_keys, ["OPENAI_API_KEY", "TAVILY_API_KEY"])
        self.assertFalse(settings.email_enabled)

    def test_environment_overrides_file_and_repr_hides_private_data(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / ".env"
            path.write_text("OPENAI_API_KEY=file-key\nEMAIL_TO=private@example.test\n")
            os.environ["OPENAI_API_KEY"] = "process-key"
            settings = Settings(_env_file=path)
        self.assertEqual(settings.openai_api_key.get_secret_value(), "process-key")
        self.assertNotIn("process-key", repr(settings))
        self.assertNotIn("private", repr(settings))

    def test_invalid_resource_limits_are_rejected(self):
        for field, invalid in [
            ("gradio_server_port", 65536),
            ("search_count", 101),
            ("search_depth", "invented"),
            ("request_timeout_seconds", -1),
        ]:
            with self.subTest(field=field), self.assertRaises(ValidationError):
                Settings(_env_file=None, **{field: invalid})
