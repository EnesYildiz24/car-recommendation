"""Websuche über die Tavily-API — ersetzt die providereigene Websuche von
Claude/OpenAI.

Grund: Server-seitige Websuche-Tools lassen das LLM selbst entscheiden, wie
viele Ergebnisse es liest — bei Haiku (kein Zugriff auf die sparsame,
serverseitig gefilterte Variante) hat das live bis zu ~159.000 Input-Tokens
für eine einzige Fahrzeugvariante verursacht. Mit einer externen Such-API
kontrollieren wir exakt, wie viel Text pro Suche in den Kontext der
Auswertungs-KI fließt — und Tavily ist bis 1000 Suchen/Monat kostenlos.
"""

import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

TAVILY_URL = "https://api.tavily.com/search"


def has_tavily() -> bool:
    return bool(settings.tavily_api_key)


def _tavily_search(query: str, max_results: int) -> list[dict]:
    try:
        response = httpx.post(
            TAVILY_URL,
            json={
                "api_key": settings.tavily_api_key,
                "query": query,
                "search_depth": "basic",  # 1 Credit/Suche statt "advanced" (2)
                "max_results": max_results,
            },
            timeout=30.0,
        )
        response.raise_for_status()
    except httpx.HTTPError:
        logger.exception("Tavily-Suche fehlgeschlagen: %r", query)
        return []
    return response.json().get("results", [])


def fetch_vehicle_images(variant_name: str, max_images: int = 5) -> list[str]:
    """Sucht mehrere Fotos zur Baureihe (nicht zur exakten Variante —
    Farbe/Ausstattung/Baujahr sind über Bildsuche nicht verlässlich
    einzugrenzen). Rein zur groben visuellen Orientierung, kein Beleg wie
    die Text-Evidence-Claims. Eigener, günstiger Call (max_results=1 hält
    die Textergebnisse klein, die Bilder kommen unabhängig davon —
    Tavily liefert dabei erfahrungsgemäß bis zu 5 Bilder)."""
    try:
        response = httpx.post(
            TAVILY_URL,
            json={
                "api_key": settings.tavily_api_key,
                "query": variant_name,
                "search_depth": "basic",
                "max_results": 1,
                "include_images": True,
            },
            timeout=15.0,
        )
        response.raise_for_status()
    except httpx.HTTPError:
        logger.exception("Tavily-Bildsuche fehlgeschlagen: %r", variant_name)
        return []
    try:
        # Ohne include_image_descriptions liefert Tavily images als reine
        # URL-Strings, nicht als Objekte mit "url"-Feld.
        images = response.json().get("images", [])
        return [u for u in images if isinstance(u, str)][:max_images]
    except (ValueError, KeyError, TypeError):
        # Bilder sind ein Nice-to-have, kein Beleg — ein unerwartetes
        # Antwortformat darf nie die ganze Recherche zum Absturz bringen.
        logger.exception("Unerwartetes Bildantwort-Format: %r", variant_name)
        return []


def gather_research_text(queries: list[str], max_results_per_query: int | None = None) -> str:
    """Führt alle Suchanfragen über Tavily aus und fasst die Ergebnisse als
    Text mit Quellen-URLs zusammen — im Format, das die Extraktions-KI
    erwartet (Titel, URL, Datum falls bekannt, Textauszug)."""
    limit = max_results_per_query or settings.tavily_max_results_per_query
    sections = []
    seen_urls: set[str] = set()
    for query in queries:
        results = _tavily_search(query, max_results=limit)
        logger.info("Tavily '%s': %d Ergebnisse", query, len(results))
        # Verschiedene Suchbegriffe (z. B. "Probleme" und "Schwachstellen")
        # treffen oft dieselbe Seite (ADAC/TÜV-Berichte tauchen mehrfach
        # auf) — jedes Duplikat wäre unnötiger Input-Text für die
        # Extraktion. Erste Fundstelle gewinnt, Rest wird übersprungen.
        fresh = [r for r in results if r.get("url") not in seen_urls]
        if len(fresh) < len(results):
            logger.info("Tavily '%s': %d Duplikate übersprungen", query, len(results) - len(fresh))
        seen_urls.update(r.get("url") for r in fresh)
        if not fresh:
            continue
        lines = [f'Suche: "{query}"']
        for r in fresh:
            title = r.get("title", "")
            url = r.get("url", "")
            content = r.get("content", "")
            published = r.get("published_date") or ""
            date_part = f" (veröffentlicht: {published})" if published else ""
            lines.append(f"- {title}{date_part}\n  URL: {url}\n  {content}")
        sections.append("\n".join(lines))
    return "\n\n".join(sections)
