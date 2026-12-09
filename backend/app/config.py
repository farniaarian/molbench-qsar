"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the MolBench QSAR & Boltz-2 server."""

    app_name: str = "MolBench QSAR Platform"
    environment: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    database_url: str = "sqlite:///./storage/molbench.db"
    storage_dir: Path = Path("./storage")
    static_dir: Path = Path("./static")
    cors_origins: str = "https://medic.cinnamonroll.ir,http://localhost:5173,http://127.0.0.1:5173,http://localhost:8005"

    default_auto_retrain_threshold: int = 5
    max_upload_bytes: int = 5 * 1024 * 1024  # 5 MB
    external_http_timeout_seconds: int = 25

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def models_dir(self) -> Path:
        path = self.storage_dir / "models"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def exports_dir(self) -> Path:
        path = self.storage_dir / "exports"
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    return settings
