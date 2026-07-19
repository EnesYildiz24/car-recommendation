from app.scoring.listing_extraction import extract_listing_numbers


def test_extracts_labeled_price_mileage_registration_privat():
    r = extract_listing_numbers(
        "VW Golf 7 1.4 TSI DSG Highline, EZ 03/2015, 71.500 km, 110 kW/150 PS. "
        "Preis: 13.900 € VB. Von privat, keine Garantie."
    )
    assert r.price == 13900
    assert r.mileage_km == 71500
    assert r.first_registration_year == 2015
    assert r.seller_type == "privat"
    assert r.notes == []


def test_extracts_bare_price_and_haendler():
    r = extract_listing_numbers("Skoda Octavia, Erstzulassung 2019, 45.000 km, 12.500 €, Autohaus Meyer")
    assert r.price == 12500
    assert r.seller_type == "haendler"


def test_bare_url_yields_nothing_no_guessing():
    r = extract_listing_numbers(
        "https://suchen.mobile.de/auto-inserat/volkswagen-golf-viii-1-5-tsi-"
        "ehybrid-style-pano-matrix-led-potsdam/443501826.html"
    )
    assert r.price is None
    assert r.mileage_km is None
    assert r.first_registration_year is None
    assert r.seller_type == "unbekannt"


def test_ambiguous_price_returns_none_with_note():
    # Neupreis UND Angebotspreis beide als bloße €-Zahl ohne Label im Satz —
    # bewusst kein "größte Zahl gewinnt"-Rätselraten.
    r = extract_listing_numbers("Vergleichbare Neuwagen kosten 35.000 €, dieser hier nur 13.900 €.")
    assert r.price is None
    assert any("Preis" in n for n in r.notes)


def test_monthly_rate_not_mistaken_for_price():
    r = extract_listing_numbers("Finanzierung ab 199 € monatlich. Kilometerstand 30.000 km.")
    # 199 liegt unter der Plausibilitätsgrenze (500 €) für einen Fahrzeugpreis.
    assert r.price is None
    assert r.mileage_km == 30000


def test_baujahr_fallback_when_no_ez():
    r = extract_listing_numbers("Opel Corsa, Baujahr 2018, 60.000 km, gepflegt.")
    assert r.first_registration_year == 2018


def test_unformatted_numbers_without_thousand_separator():
    # Ohne Tausenderpunkt geschrieben — Regression: wurde vorher auf die
    # ersten 3 Ziffern abgeschnitten (9500 -> 950).
    r = extract_listing_numbers("Preis 9500 EUR, 71500 km, EZ 03.2015")
    assert r.price == 9500
    assert r.mileage_km == 71500
    assert r.first_registration_year == 2015


def test_registration_with_month_name():
    r = extract_listing_numbers("Erstzulassung: März 2015")
    assert r.first_registration_year == 2015


def test_german_compound_words_for_seller_type():
    # Kein Leerzeichen zwischen Suchbegriff und Anschlusswort — Regression:
    # \bhändler\b griff bei "Händlerfahrzeug" wegen fehlender Wortgrenze nicht.
    assert extract_listing_numbers("Gepflegtes Händlerfahrzeug, 12.500 €").seller_type == "haendler"
    assert extract_listing_numbers("Privatverkauf ohne Garantie").seller_type == "privat"
