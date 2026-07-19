"""gather_research_text() dedupliziert Treffer über alle Suchanfragen
hinweg — verschiedene Suchbegriffe treffen oft dieselbe Seite (ADAC/TÜV-
Berichte tauchen bei "Probleme" und "Schwachstellen" gleichzeitig auf),
jedes Duplikat wäre unnötiger Input-Text für die teure Extraktion."""

import app.search as search_module
from app.search import gather_research_text


def test_gather_research_text_dedupes_across_queries(monkeypatch):
    fixture = {
        "bekannte Probleme": [
            {"title": "ADAC-Bericht", "url": "https://adac.de/x", "content": "Bericht A"},
            {"title": "Forum-Post", "url": "https://forum.de/1", "content": "Post 1"},
        ],
        "Schwachstellen": [
            # Gleiche URL wie oben — muss übersprungen werden.
            {"title": "ADAC-Bericht", "url": "https://adac.de/x", "content": "Bericht A"},
            {"title": "Forum-Post 2", "url": "https://forum.de/2", "content": "Post 2"},
        ],
    }

    def fake_search(query, max_results):
        return fixture.get(query, [])

    monkeypatch.setattr(search_module, "_tavily_search", fake_search)

    text = gather_research_text(["bekannte Probleme", "Schwachstellen"], max_results_per_query=4)

    assert text.count("https://adac.de/x") == 1
    assert "https://forum.de/1" in text
    assert "https://forum.de/2" in text
