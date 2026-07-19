from pydantic import Field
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

    # Auth: Login ist für die ganze App Pflicht (nicht nur für die
    # kostenpflichtigen Endpunkte) — die Seite verursacht echte API-Kosten,
    # jedes Konto muss vom Admin manuell freigeschaltet werden, siehe
    # is_approved auf app.models_db.User.
    #
    # Komma-getrennter String statt list[str]: pydantic-settings würde bei
    # einem list[str]-Feld JSON-Syntax in der .env erwarten
    # (ADMIN_EMAILS=["a@x.com"]) — für eine .env-Datei unpraktisch.
    # alias nötig: ohne ihn erwartet pydantic-settings die Env-Var
    # ADMIN_EMAILS_RAW (Feldname + Suffix), nicht ADMIN_EMAILS.
    admin_emails_raw: str = Field(default="", alias="ADMIN_EMAILS")

    session_ttl_days: int = 14
    email_token_ttl_hours: int = 24
    # True nur mit echtem HTTPS-Deployment — ein Secure-Cookie wird über
    # reines http://localhost vom Browser gar nicht erst gesetzt.
    cookie_secure: bool = False

    # SMTP (Gmail — braucht ein App-Passwort, nicht das normale
    # Google-Passwort, siehe backend/.env.example).
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 465
    smtp_user: str | None = None
    smtp_password: str | None = None
    # true in Tests/lokaler Entwicklung ohne SMTP-Zugang — siehe
    # app/auth/email.py MOCK_OUTBOX, kein echter Versand, keine Kosten.
    mock_email: bool = False

    # Für Verifizierungslinks in E-Mails (das Frontend, nicht das Backend).
    frontend_base_url: str = "http://localhost:3000"

    @property
    def admin_emails(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails_raw.split(",") if e.strip()}


settings = Settings()
