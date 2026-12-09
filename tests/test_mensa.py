import datetime
import pathlib

import mensa

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "academica_2026-12-09.html"


def test_parse_menu():
    dishes = mensa.parse_menu(FIXTURE.read_text(encoding="utf-8"))
    assert [d.counter for d in dishes] == ["Standardgerichte", "Standardgerichte", "Wok", "Wok"]
    first = dishes[0]
    assert first.category == "Tellergericht mit Fleisch"
    assert first.title == "Ostfrieseneintopf mit Rinderhack und Käse | Fladenbrot"
    assert first.meat == [mensa.MeatType.RIND, mensa.MeatType.GEFLUEGEL]
    assert first.price_student == "2,60 €"
    assert dishes[3].meat == [mensa.MeatType.VEGETARIAN, mensa.MeatType.VEGAN]


def test_displayed_date():
    assert mensa.displayed_date(FIXTURE.read_text(encoding="utf-8")) == datetime.date(2026, 12, 9)


def test_fallback_day_is_not_returned(monkeypatch):
    """The website shows another day's plan for days without a menu; that must result in an empty menu."""
    monkeypatch.setattr(mensa, "fetch_html", lambda canteen, date: FIXTURE.read_text(encoding="utf-8"))
    canteen = mensa.Canteens.MENSA_ACADEMICA
    assert len(mensa.fetch_menu(canteen, datetime.date(2026, 12, 9))) == 4
    assert mensa.fetch_menu(canteen, datetime.date(2026, 12, 25)) == []
