"""Settings, read from environment variables or the .env file."""

import os
from dataclasses import dataclass, field

DEFAULT_MODEL = "gemini-3.5-flash-lite"
REQUIRED = (
    "GEMINI_API_KEY",
    "SERVICENOW_INSTANCE_URL",
    "SERVICENOW_USERNAME",
    "SERVICENOW_PASSWORD",
)


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = field(repr=False)
    servicenow_url: str
    servicenow_username: str
    servicenow_password: str = field(repr=False)
    gemini_model: str = DEFAULT_MODEL
    webhook_secret: str = field(default="", repr=False)

    @classmethod
    def from_env(cls) -> "Settings":
        missing = [name for name in REQUIRED if not os.getenv(name)]
        if missing:
            raise RuntimeError(f"Add these settings to .env: {', '.join(missing)}")
        return cls(
            gemini_api_key=os.environ["GEMINI_API_KEY"],
            servicenow_url=os.environ["SERVICENOW_INSTANCE_URL"].rstrip("/"),
            servicenow_username=os.environ["SERVICENOW_USERNAME"],
            servicenow_password=os.environ["SERVICENOW_PASSWORD"],
            gemini_model=os.getenv("GEMINI_MODEL") or DEFAULT_MODEL,
            webhook_secret=os.getenv("WEBHOOK_SECRET", ""),
        )
