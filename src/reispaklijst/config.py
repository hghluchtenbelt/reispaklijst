"""Application configuration loaded from environment variables."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    site_url: str
    esim_api_base_url: str
    esim_api_token: str
    contact_email: str

    @property
    def has_esim_api(self) -> bool:
        return len(self.esim_api_token) >= 32


def load_settings() -> Settings:
    return Settings(
        site_url=os.environ.get("SITE_URL", "https://reispaklijst.nl").rstrip("/"),
        esim_api_base_url=os.environ.get(
            "ESIM_API_BASE_URL", "https://esimreisvergelijker.nl/api/v1"
        ).rstrip("/"),
        esim_api_token=os.environ.get("ESIM_API_TOKEN", "").strip(),
        contact_email=os.environ.get("CONTACT_EMAIL", "").strip(),
    )
