"""Generazione degli output: assegnazioni, prospetto, TXT, PDF, grafici.

PDF e grafici sono opzionali: senza fpdf2/matplotlib vengono saltati con un
avviso, il resto della pipeline funziona con la sola libreria standard.
"""
import csv
from pathlib import Path

from .aggregazione import aggrega, eur, pct
from .parsing import parse_importo

CAMPI = ["numero", "data", "commessa", "prestazione", "quota_eur",
         "rigo", "area", "regola", "flag", "oggetto"]


def scrivi_assegnazioni(percorso, righe):
    with open(percorso, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(CAMPI)
        for r in righe:
            w.writerow([r["numero"], r["data"], r["commessa"], r["prestazione"],
                        eur(r["quota"]), r["rigo"], r["area"], r["regola"],
                        r["flag"], r["oggetto"]])


def leggi_assegnazioni(percorso):
    righe = []
    with open(percorso, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            righe.append(dict(numero=r["numero"], data=r["data"], commessa=r["commessa"],
                              prestazione=r["prestazione"],
                              quota=parse_importo(r["quota_eur"]) or 0,
                              rigo=r["rigo"].strip(), area=r["area"].strip(),
                              regola=r["regola"], flag=r["flag"], oggetto=r["oggetto"]))
    return righe


def _tronca(testo, n):
    return testo if len(testo) <= n else testo[:n - 1].rstrip() + "…"


def scrivi_prospetto(percorso, anno, righe, scarti, totale, n_fatture, modello,
                     nome_assegnazioni):
    comp_tip, num_inc, pct_tip, comp_area, pct_area = aggrega(righe)
    non_classificato = sum(r["quota"] for r in righe if not r["rigo"])
    senza_area = totale - sum(comp_area.values())
    da_verificare = [r for r in righe if r["flag"]]

    out = []
    out.append("# Quadro C — ISA %s (%s) — anno d'imposta %s\n"
               % (modello["codice"], modello["professione"], anno))
    out.append("Fatture valide: **%d** — Compensi totali: **%s euro**." % (n_fatture, eur(totale)))
    if scarti:
        out.append("Fatture escluse: %s." % ", ".join(
            "%s (%s)" % (s["numero"], s["motivo"]) for s in scarti))
    out.append("\nI valori derivano esclusivamente dalle fatture %s: i righi senza" % anno)
    out.append("fatture restano in bianco. La validazione finale spetta al professionista.\n")

    out.append("## Tipologia dell'attività\n")
    out.append("| Rigo | Descrizione | N. incarichi | % compensi | Compensi (euro) |")
    out.append("|------|-------------|-------------:|-----------:|----------------:|")
    for rigo, descr in modello["tipologie"].items():
        if rigo in comp_tip:
            out.append("| %s | %s | %d | %s | %s |" % (
                rigo, descr, num_inc[rigo], pct(pct_tip[rigo]), eur(comp_tip[rigo])))
        else:
            out.append("| %s | %s |  |  |  |" % (rigo, descr))
    out.append("| | **Totale** | | **%s** | **%s** |" % (
        pct(sum(pct_tip.values())), eur(sum(comp_tip.values()))))

    out.append("\n## Aree specialistiche\n")
    out.append("| Rigo | Descrizione | % compensi | Compensi (euro) |")
    out.append("|------|-------------|-----------:|----------------:|")
    for rigo, descr in modello["aree"].items():
        if rigo in comp_area:
            out.append("| %s | %s | %s | %s |" % (
                rigo, descr, pct(pct_area[rigo]), eur(comp_area[rigo])))
        else:
            out.append("| %s | %s |  |  |" % (rigo, descr))
    out.append("| | **Totale** | **%s** | **%s** |" % (
        pct(sum(pct_area.values())), eur(sum(comp_area.values()))))

    if non_classificato:
        out.append("\n⚠ **Compensi non classificati: %s euro** — risolvere prima della trascrizione."
                   % eur(non_classificato))
    if senza_area:
        out.append("\n⚠ **Compensi senza area specialistica: %s euro** — assegnare un'area"
                   " alle commesse coinvolte." % eur(senza_area))
    if da_verificare:
        out.append("\n## Voci segnalate (STIMA / DA VERIFICARE)\n")
        out.append("| Fattura | Prestazione | Quota (euro) | Rigo | Flag |")
        out.append("|---------|-------------|-------------:|------|------|")
        for r in da_verificare:
            out.append("| %s | %s | %s | %s | %s |" % (
                r["numero"], r["prestazione"], eur(r["quota"]), r["rigo"] or "—", r["flag"]))
        out.append("\nLe voci STIMA derivano da ripartizioni in parti uguali: correggere")
        out.append("`%s` se necessario e rieseguire." % nome_assegnazioni)

    Path(percorso).write_text("\n".join(out) + "\n", encoding="utf-8")


def scrivi_txt(percorso, anno, righe, scarti, totale, n_fatture, modello):
    """Tabella in testo a larghezza fissa, allegabile a una mail."""
    comp_tip, num_inc, pct_tip, comp_area, pct_area = aggrega(righe)
    L = 100
    out = []
    out.append("QUADRO C - ISA %s (%s) - ANNO D'IMPOSTA %s"
               % (modello["codice"], modello["professione"].upper(), anno))
    out.append("Fatture valide: %d - Compensi totali: %s euro" % (n_fatture, eur(totale)))
    out.append("I righi non elencati restano in bianco (nessuna fattura %s)." % anno)
    out.append("")
    out.append("TIPOLOGIA DELL'ATTIVITA'")
    out.append("-" * L)
    out.append("%-5s %-66s %5s %9s %12s" % ("Rigo", "Descrizione", "N.", "%", "Euro"))
    out.append("-" * L)
    for rigo, descr in modello["tipologie"].items():
        if rigo in comp_tip:
            out.append("%-5s %-66s %5d %9s %12s" % (
                rigo, _tronca(descr, 66), num_inc[rigo], pct(pct_tip[rigo]), eur(comp_tip[rigo])))
    out.append("-" * L)
    out.append("%-5s %-66s %5s %9s %12s" % (
        "", "TOTALE", "", pct(sum(pct_tip.values())), eur(sum(comp_tip.values()))))
    out.append("")
    out.append("AREE SPECIALISTICHE")
    out.append("-" * L)
    out.append("%-5s %-66s %5s %9s %12s" % ("Rigo", "Descrizione", "", "%", "Euro"))
    out.append("-" * L)
    for rigo, descr in modello["aree"].items():
        if rigo in comp_area:
            out.append("%-5s %-66s %5s %9s %12s" % (
                rigo, _tronca(descr, 66), "", pct(pct_area[rigo]), eur(comp_area[rigo])))
    out.append("-" * L)
    out.append("%-5s %-66s %5s %9s %12s" % (
        "", "TOTALE", "", pct(sum(pct_area.values())), eur(sum(comp_area.values()))))
    if scarti:
        out.append("")
        out.append("Fatture escluse: %s" % ", ".join(s["numero"] for s in scarti))
    Path(percorso).write_text("\n".join(out) + "\n", encoding="utf-8")


def _trova_font():
    """Cerca un font TTF unicode su Windows, Linux e macOS."""
    candidati = [
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("/System/Library/Fonts/Supplemental/Arial.ttf",
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ]
    for normale, grassetto in candidati:
        if Path(normale).exists():
            return normale, grassetto if Path(grassetto).exists() else normale
    return None, None


def scrivi_pdf(percorso, anno, righe, scarti, totale, n_fatture, modello):
    """Tabella in PDF (A4). Ritorna False se fpdf2 non e' installato."""
    try:
        from fpdf import FPDF
    except ImportError:
        return False
    comp_tip, num_inc, pct_tip, comp_area, pct_area = aggrega(righe)
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    normale, grassetto = _trova_font()
    if normale:
        pdf.add_font("Unicode", fname=normale)
        pdf.add_font("Unicode", style="B", fname=grassetto)
        font = "Unicode"
    else:
        font = "helvetica"  # niente TTF: i caratteri non latin-1 vengono sostituiti

    def testo(s):
        return s if font == "Unicode" else s.encode("latin-1", "replace").decode("latin-1")

    def riga(cells, bold=False, fill=False):
        pdf.set_font(font, "B" if bold else "", 8.5)
        larghezze = (12, 118, 16, 20, 24)
        allinea = ("L", "L", "R", "R", "R")
        for t, w, a in zip(cells, larghezze, allinea):
            pdf.cell(w, 6, testo(str(t)), border="B", align=a, fill=fill)
        pdf.ln()

    pdf.set_font(font, "B", 13)
    pdf.cell(0, 8, testo("Quadro C - ISA %s (%s) - anno d'imposta %s"
                         % (modello["codice"], modello["professione"], anno)))
    pdf.ln(9)
    pdf.set_font(font, "", 9)
    pdf.cell(0, 5, testo("Fatture valide: %d - Compensi totali: %s euro" % (n_fatture, eur(totale))))
    pdf.ln(5)
    pdf.cell(0, 5, testo("I righi non elencati restano in bianco (nessuna fattura %s)." % anno))
    pdf.ln(9)

    pdf.set_fill_color(235, 225, 240)
    pdf.set_font(font, "B", 10)
    pdf.cell(0, 7, testo("Tipologia dell'attività"))
    pdf.ln(8)
    riga(("Rigo", "Descrizione", "N.", "%", "Euro"), bold=True, fill=True)
    for rigo, descr in modello["tipologie"].items():
        if rigo in comp_tip:
            riga((rigo, _tronca(descr, 80), num_inc[rigo], pct(pct_tip[rigo]), eur(comp_tip[rigo])))
    riga(("", "TOTALE", "", pct(sum(pct_tip.values())), eur(sum(comp_tip.values()))), bold=True)

    pdf.ln(6)
    pdf.set_font(font, "B", 10)
    pdf.cell(0, 7, testo("Aree specialistiche"))
    pdf.ln(8)
    riga(("Rigo", "Descrizione", "", "%", "Euro"), bold=True, fill=True)
    for rigo, descr in modello["aree"].items():
        if rigo in comp_area:
            riga((rigo, _tronca(descr, 80), "", pct(pct_area[rigo]), eur(comp_area[rigo])))
    riga(("", "TOTALE", "", pct(sum(pct_area.values())), eur(sum(comp_area.values()))), bold=True)

    if scarti:
        pdf.ln(4)
        pdf.set_font(font, "", 8)
        pdf.cell(0, 5, testo("Fatture escluse: %s" % ", ".join(s["numero"] for s in scarti)))
    pdf.output(str(percorso))
    return True


def scrivi_grafici(percorso, anno, righe, modello):
    """Due grafici a torta (tipologie e aree). Ritorna False senza matplotlib."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return False
    comp_tip, _, pct_tip, comp_area, pct_area = aggrega(righe)

    fig, assi = plt.subplots(1, 2, figsize=(15, 8.5))
    blocchi = (
        (assi[0], "Tipologia dell'attività", comp_tip, pct_tip, modello["tipologie"]),
        (assi[1], "Aree specialistiche", comp_area, pct_area, modello["aree"]),
    )
    for ax, titolo, comp, pcts, descrizioni in blocchi:
        if not comp:
            ax.axis("off")
            continue
        voci = sorted(comp, key=comp.get, reverse=True)
        base = sum(comp.values())
        colori = plt.cm.tab20.colors
        fette, _, _ = ax.pie(
            [comp[v] for v in voci],
            labels=[v if comp[v] / base >= 0.02 else "" for v in voci],
            startangle=90, counterclock=False,
            colors=[colori[i % len(colori)] for i in range(len(voci))],
            autopct=lambda p: "%.1f%%" % p if p >= 3 else "",
            pctdistance=0.75, textprops={"fontsize": 9})
        legenda = ["%s — %s (%s%%)" % (v, _tronca(descrizioni[v], 48), pct(pcts[v]))
                   for v in voci]
        ax.legend(fette, legenda, loc="upper center", bbox_to_anchor=(0.5, 0.02),
                  fontsize=8, frameon=False)
        ax.set_title(titolo, fontsize=12, pad=12)
    fig.suptitle("Quadro C — ISA %s — anno d'imposta %s — ripartizione compensi"
                 % (modello["codice"], anno), fontsize=14)
    fig.savefig(percorso, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return True
