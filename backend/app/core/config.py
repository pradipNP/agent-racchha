from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Racchha AI"
    app_version: str = "0.1.0"
    host: str = "127.0.0.1"
    port: int = 8000
    gemini_api_key: str | None = None
    gemini_model: str = ""
    gemini_request_timeout_seconds: float = 15.0
    goal_max_replan_attempts: int = 2
    goal_max_actions_per_replan: int = 5
    goal_replan_timeout_seconds: float = 15.0
    tts_voice: str | None = "Hemant"
    tts_rate_wpm: int = 175
    tts_volume: float = 0.88
    tts_enable_pauses: bool = True
    ffmpeg_path: str | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
