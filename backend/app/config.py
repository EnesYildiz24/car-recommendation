from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./dev.db"

    # LLM-Provider: "auto" wählt anthropic > openai > mock, je nachdem
    # welcher API-Key gesetzt ist. MOCK_LLM=true erzwingt den Mock-Modus.
    llm_provider: str = "auto"  # auto | anthropic | openai | mock
    mock_llm: bool = False

    anthropic_api_key: str | None = None
    # Bewusst das günstige Modell als Standard — teurere Modelle nur nach
    # expliziter Entscheidung des Betreibers per ANTHROPIC_MODEL setzen.
    anthropic_model: str = "claude-haiku-4-5"
    openai_api_key: str | None = None
    # Günstiges Modell als Standard — siehe anthropic_model oben.
    openai_model: str = "gpt-5-mini"

    dossier_max_age_days: int = 90
    # Kandidatenlisten sind weniger flüchtig als Zuverlässigkeitsdaten
    # (Marktpreise/Modellauswahl ändern sich langsam), gleicher Zeitraum
    # wie beim Dossier-Cache ist trotzdem ein vernünftiger Standard.
    candidate_cache_max_age_days: int = 90

    # Externe Such-API statt der providereigenen Websuche von Claude/OpenAI.
    # Grund: Haiku kann nur die einfache Claude-Websuche ohne serverseitige
    # Ergebnisfilterung nutzen — live gemessen ~159.000 Input-Tokens für eine
    # einzige Fahrzeugvariante. Mit Tavily kontrollieren wir exakt, wie viel
    # Text pro Suche in den Kontext der Auswertungs-KI fließt (kostenlos bis
    # 1000 Suchen/Monat).
    tavily_api_key: str | None = None
    tavily_max_results_per_query: int = 4

    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
