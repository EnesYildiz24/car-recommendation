from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./dev.db"
    openai_api_key: str | None = None
    openai_model: str = "gpt-5"
    # Ohne API-Key läuft das System im Mock-Modus mit Fixture-Daten.
    mock_llm: bool = True
    dossier_max_age_days: int = 90
    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
