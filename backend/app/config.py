from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./dev.db"

    # LLM-Provider: "auto" wählt anthropic > openai > mock, je nachdem
    # welcher API-Key gesetzt ist. MOCK_LLM=true erzwingt den Mock-Modus.
    llm_provider: str = "auto"  # auto | anthropic | openai | mock
    mock_llm: bool = False

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-4-8"
    openai_api_key: str | None = None
    openai_model: str = "gpt-5"

    dossier_max_age_days: int = 90
    # Obergrenze für Websuchen pro Fahrzeugvariante (Kostenkontrolle)
    research_max_searches: int = 6
    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
