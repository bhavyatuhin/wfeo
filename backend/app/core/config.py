"""Application settings. All credentials come from environment variables, never from code."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    cors_origins: str = "http://localhost:5173"

    # Optional until PostGIS is actually required (see PROJECT_DECISIONS.md D-005).
    database_url: SecretStr | None = None

    # Copernicus Data Space Ecosystem (Sentinel-1). Free account required.
    cdse_username: str | None = None
    cdse_password: SecretStr | None = None

    # NASA Earthdata Login (GPM IMERG). Free account required.
    earthdata_username: str | None = None
    earthdata_password: SecretStr | None = None

    # Open-Meteo: optional; the free tier needs no key.
    open_meteo_api_key: SecretStr | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
