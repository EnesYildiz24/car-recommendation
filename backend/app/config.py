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
    # Kostenkontrolle: Haiku kann nur die einfache Websuche ohne
    # serverseitige Ergebnisfilterung nutzen (die neuere, sparsamere Variante
    # verlangt Opus/Sonnet-Tier) — jede Suche zieht dadurch viel Rohtext in
    # den Kontext. Live gemessen: eine Variante mit max_uses=6 kam auf
    # ~159.000 Input-Tokens (~0,19 $) für die Recherche-Phase allein.
    # Obergrenze für Websuchen pro Fahrzeugvariante:
    research_max_searches: int = 3
    # Obergrenze, wie viele vorgefilterte Kandidaten tatsächlich recherchiert
    # werden — ohne Deckel kostet ein Lauf mit z. B. 12 überlebenden
    # Kandidaten das 12-fache einer einzelnen Recherche.
    research_max_candidates: int = 6
    cors_origins: list[str] = ["http://localhost:3000"]


settings = Settings()
