"""Lettura e normalizzazione del CSV fatture.

Il formato del CSV (separatore, nomi colonna, formato data) e' configurabile
nella sezione "formato_csv" del file regole, cosi' da accettare l'export di
qualsiasi gestionale. Gli importi sono gestiti in centesimi (interi) per
evitare errori di virgola mobile.
"""
import csv
import unicodedata
from datetime import datetime

FORMATO_DEFAULT = {
    "separatore": ";",
    "formato_data": "%d/%m/%Y",
    "colonne": {
        "numero": "Numero Fattura",
        "data": "Data",
        "importo": "Importo (€)",
        "oggetto": "Oggetto della Prestazione",
    },
    "scarta_se_contiene": ["non presente nel sistema"],
}


def parse_importo(testo):
    """'6.412,80' -> 641280 centesimi. Ritorna None se non parsabile."""
    testo = (testo or "").strip()
    if not testo or testo.upper() == "N/A":
        return None
    try:
        return int(round(float(testo.replace(".", "").replace(",", ".")) * 100))
    except ValueError:
        return None


def parse_data(testo, formato="%d/%m/%Y"):
    """'10/01/2025' -> '2025-01-10'. Ritorna None se non parsabile."""
    testo = (testo or "").strip()
    if not testo or testo.upper() == "N/A":
        return None
    try:
        return datetime.strptime(testo, formato).date().isoformat()
    except ValueError:
        return None


def normalizza(testo):
    """Minuscolo, accenti rimossi: rende i pattern robusti a maiuscole/accenti."""
    testo = unicodedata.normalize("NFKD", testo.lower())
    return "".join(c for c in testo if not unicodedata.combining(c))


def leggi_fatture(percorso, formato=None):
    """Ritorna (fatture_valide, scarti). Ogni fattura: numero, data, importo, oggetto."""
    fmt = dict(FORMATO_DEFAULT, **(formato or {}))
    col = dict(FORMATO_DEFAULT["colonne"], **fmt.get("colonne", {}))
    valide, scarti = [], []
    with open(percorso, encoding="utf-8-sig", newline="") as f:
        for riga in csv.DictReader(f, delimiter=fmt["separatore"]):
            numero = (riga.get(col["numero"]) or "").strip()
            data = parse_data(riga.get(col["data"]), fmt["formato_data"])
            importo = parse_importo(riga.get(col["importo"]))
            oggetto = (riga.get(col["oggetto"]) or "").strip()
            segnaposto = any(s in oggetto.lower() for s in fmt["scarta_se_contiene"])
            if importo is None or data is None or segnaposto:
                scarti.append({"numero": numero, "motivo": oggetto or "dati mancanti"})
            else:
                valide.append({"numero": numero, "data": data,
                               "importo": importo, "oggetto": oggetto})
    return valide, scarti
