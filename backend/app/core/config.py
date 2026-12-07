
"""Application settings. All credentials come from environment variables, never from code."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    cors_origins: str = "http://localhost:5173"
    data_dir: str | None = None

    # Copernicus Data Space credentials
    cdse_username: str | None = None
    cdse_password: SecretStr | None = None

    # NASA Earthdata credentials
    earthdata_username: str | None = None
    earthdata_password: SecretStr | None = None

    # Database connection string may contain credentials.
    database_url: SecretStr | None = None

    open_meteo_api_key: SecretStr | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    # OpenStreetMap Overpass API.
    # OSMnx automatically appends /interpreter.
    overpass_url: str = "https://maps.mail.ru/osm/tools/overpass/api"
    osm_contact: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
