"""Application configuration loaded from environment variables."""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "LOOP"
    app_env: str = "development"
    host: str = "127.0.0.1"
    port: int = 8000

    frontend_origin: str = "http://localhost:5173"

    enable_cloud_ai: bool = False
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    model_provider: str = "auto"
    model_path: str = "ml/checkpoints/include_no_cnn_transformer_small.pth"
    model_manifest_path: str = "ml/manifests/include_transformer_small_manifest.json"

    recognition_interval_ms: int = 150
    confidence_threshold: float = 0.60
    stability_count: int = 3
    release_duration_ms: int = 350
    max_window_frames: int = 169

    save_conversation_history: bool = False
    allow_external_video_upload: bool = False
    db_path: str = "backend/loop_local.db"

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / "backend" / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def resolve_path(self, rel_or_abs: str) -> Path:
        p = Path(rel_or_abs)
        return p if p.is_absolute() else (ROOT_DIR / p)


settings = Settings()
