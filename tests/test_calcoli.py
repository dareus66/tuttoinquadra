"""Test delle parti di calcolo: un bug qui produce dichiarazioni sbagliate."""
import json
from pathlib import Path

from tuttoinquadra.aggregazione import aggrega, eur, pct, resto_maggiore
from tuttoinquadra.classificazione import classifica, ripartisci
from tuttoinquadra.parsing import leggi_fatture, parse_data, parse_importo

ESEMPI = Path(__file__).parent.parent / "esempi"


def test_parse_importo():
    assert parse_importo("6.412,80") == 641280
    assert parse_importo("900,00") == 90000
    assert parse_importo("1.234.567,89") == 123456789
    assert parse_importo("N/A") is None
    assert parse_importo("") is None
    assert parse_importo("abc") is None


def test_parse_data():
    assert parse_data("10/01/2025") == "2025-01-10"
    assert parse_data("N/A") is None
    assert parse_data("2025-01-10") is None  # formato diverso da quello atteso
    assert parse_data("2025-01-10", "%Y-%m-%d") == "2025-01-10"


def test_eur_pct():
    assert eur(641280) == "6.412,80"
    assert eur(105371_89) == "105.371,89"
    assert pct(1972) == "19,72"


def test_ripartisci_somma_esatta():
    # qualunque ripartizione deve restituire esattamente l'importo di partenza
    for importo in (10000, 10001, 99999, 1):
        for pesi in ([1, 1, 1], [3000, 1750, 1750], [1]):
            assert sum(ripartisci(importo, pesi)) == importo


def test_resto_maggiore_somma_100():
    casi = [
        {"a": 1, "b": 1, "c": 1},
        {"a": 333, "b": 333, "c": 334},
        {"a": 1, "b": 99999},
        {"a": 641280},
    ]
    for valori in casi:
        assert sum(resto_maggiore(valori).values()) == 10000
    assert resto_maggiore({}) == {}


def test_pipeline_esempio():
    """End-to-end sui dati di esempio: parsing, classificazione, quadrature."""
    regole = json.loads((ESEMPI / "regole_esempio.json").read_text(encoding="utf-8"))
    fatture, scarti = leggi_fatture(ESEMPI / "fatture_esempio.csv", regole["formato_csv"])
    assert len(fatture) == 9
    assert len(scarti) == 1 and scarti[0]["numero"] == "2/00"

    totale = sum(f["importo"] for f in fatture)
    righe = classifica(fatture, regole)
    assert sum(r["quota"] for r in righe) == totale  # nessun centesimo perso

    comp_tip, num_inc, pct_tip, comp_area, pct_area = aggrega(righe)
    assert sum(pct_tip.values()) == 10000
    assert sum(pct_area.values()) == 10000
    # le due fatture di via Roma (acconto+saldo) contano come un solo incarico
    assert num_inc["C16"] == 1
    # la CTU finisce nel rigo dedicato
    assert comp_tip["C20"] == 120000
