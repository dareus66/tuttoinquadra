"""Interfaccia a riga di comando di TuttoInquadra."""
import argparse
import json
import sys
from pathlib import Path

from .aggregazione import eur
from .classificazione import classifica
from .output import (leggi_assegnazioni, scrivi_assegnazioni, scrivi_grafici,
                     scrivi_pdf, scrivi_prospetto, scrivi_txt)
from .parsing import leggi_fatture


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="tuttoinquadra",
        description="Dalle fatture al Quadro C degli ISA: classificazione, "
                    "quadratura e prospetti pronti da trascrivere.")
    p.add_argument("anno", help="anno d'imposta (es. 2025)")
    p.add_argument("--fatture", help="CSV fatture (default: fatture_<anno>.csv)")
    p.add_argument("--regole", default="regole_classificazione.json",
                   help="file regole di classificazione")
    p.add_argument("--modello", default=None,
                   help="file JSON del modello ISA (default: modelli/ek18u.json)")
    p.add_argument("--out", default="out", help="cartella degli output allegabili")
    p.add_argument("--rigenera", action="store_true",
                   help="ricrea le assegnazioni dalle regole, sovrascrivendo le correzioni manuali")
    args = p.parse_args(argv)

    anno = args.anno
    fatture_csv = Path(args.fatture or "fatture_%s.csv" % anno)
    modello_path = Path(args.modello) if args.modello else (
        Path(__file__).parent.parent / "modelli" / "ek18u.json")
    assegnazioni_csv = Path("assegnazioni_%s.csv" % anno)
    prospetto_md = Path("QUADRO_C_%s.md" % anno)
    dettaglio_csv = Path("dettaglio_quadro_c_%s.csv" % anno)

    for percorso, descr in ((fatture_csv, "fatture"), (Path(args.regole), "regole"),
                            (modello_path, "modello ISA")):
        if not percorso.exists():
            sys.exit("File %s non trovato: %s" % (descr, percorso))

    regole = json.loads(Path(args.regole).read_text(encoding="utf-8"))
    modello = json.loads(modello_path.read_text(encoding="utf-8"))
    fatture, scarti = leggi_fatture(fatture_csv, regole.get("formato_csv"))
    if not fatture:
        sys.exit("Nessuna fattura valida in %s" % fatture_csv)
    totale = sum(f["importo"] for f in fatture)

    if assegnazioni_csv.exists() and not args.rigenera:
        righe = leggi_assegnazioni(assegnazioni_csv)
        print("Assegnazioni lette da %s (usa --rigenera per ricrearle dalle regole)."
              % assegnazioni_csv)
    else:
        righe = classifica(fatture, regole)
        scrivi_assegnazioni(assegnazioni_csv, righe)
        print("Bozza assegnazioni scritta in %s." % assegnazioni_csv)

    somma_quote = sum(r["quota"] for r in righe)
    if somma_quote != totale:
        sys.exit("ERRORE quadratura: quote %s != fatture %s (assegnazioni modificate a mano?)"
                 % (eur(somma_quote), eur(totale)))

    scrivi_prospetto(prospetto_md, anno, righe, scarti, totale, len(fatture),
                     modello, assegnazioni_csv.name)
    scrivi_assegnazioni(dettaglio_csv, righe)

    out_dir = Path(args.out)
    out_dir.mkdir(exist_ok=True)
    txt = out_dir / ("QUADRO_C_%s.txt" % anno)
    pdf = out_dir / ("QUADRO_C_%s.pdf" % anno)
    png = out_dir / ("GRAFICI_QUADRO_C_%s.png" % anno)
    scrivi_txt(txt, anno, righe, scarti, totale, len(fatture), modello)
    pdf_ok = scrivi_pdf(pdf, anno, righe, scarti, totale, len(fatture), modello)
    png_ok = scrivi_grafici(png, anno, righe, modello)

    print("Fatture valide: %d, escluse: %d. Compensi: %s euro."
          % (len(fatture), len(scarti), eur(totale)))
    print("Quote assegnate: %s euro (quadratura OK)." % eur(somma_quote))
    print("Prospetto: %s - Dettaglio audit: %s" % (prospetto_md, dettaglio_csv))
    allegati = [txt.name]
    allegati.append(pdf.name if pdf_ok else "(PDF saltato: pip install fpdf2)")
    allegati.append(png.name if png_ok else "(grafici saltati: pip install matplotlib)")
    print("Allegati in %s%s: %s" % (out_dir, "\\" if "\\" in str(txt) else "/",
                                    ", ".join(allegati)))
