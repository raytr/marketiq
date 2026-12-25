"""Runtime settings. Reading configuration never changes the process environment."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        str_strip_whitespace=True,
        hide_input_in_errors=True,
        frozen=True,
    )

    openai_api_key: SecretStr = SecretStr("")
    tavily_api_key: SecretStr = SecretStr("")
    openai_model: str = Field(default="gpt-4o-mini", min_length=1)

    max_question_chars: int = Field(default=2000, ge=100, le=10000)
    search_count: int = Field(default=6, ge=5, le=10)
    search_depth: Literal["basic", "advanced"] = "advanced"
    results_per_search: int = Field(default=4, ge=1, le=5)
    source_chars: int = Field(default=1600, ge=500, le=2500)
    request_timeout_seconds: int = Field(default=120, ge=5, le=300)

    email_enabled: bool = False
    resend_api_key: SecretStr = SecretStr("")
    email_from: str = Field(default="", repr=False)
    email_to: str = Field(default="", repr=False)

    gradio_server_name: str = Field(default="127.0.0.1", min_length=1)
    gradio_server_port: int = Field(default=7860, ge=1, le=65535)

    @property
    def missing_keys(self) -> list[str]:
        keys = {"OPENAI_API_KEY": self.openai_api_key, "TAVILY_API_KEY": self.tavily_api_key}
        return [name for name, key in keys.items() if not key.get_secret_value().strip()]
