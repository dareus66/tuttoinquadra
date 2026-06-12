"""Aggregazione per rigo e quadratura delle percentuali a 100."""
from collections import defaultdict


def resto_maggiore(valori, totale_punti=10000):
    """Percentuali in centesimi di punto (10000 = 100,00%) che sommano esatte:
    arrotondamento per difetto, poi i punti residui ai resti maggiori."""
    base = sum(valori.values())
    if base == 0:
        return {}
    grezze = {k: v * totale_punti / base for k, v in valori.items()}
    pavimento = {k: int(v) for k, v in grezze.items()}
    residuo = totale_punti - sum(pavimento.values())
    for k in sorted(grezze, key=lambda k: grezze[k] - pavimento[k], reverse=True)[:residuo]:
        pavimento[k] += 1
    return pavimento


def aggrega(righe):
    """Ritorna (compensi_tipologia, incarichi_per_rigo, pct_tipologia,
    compensi_area, pct_area). Gli incarichi contano le commesse distinte."""
    comp_tip, comp_area = defaultdict(int), defaultdict(int)
    incarichi = defaultdict(set)
    for r in righe:
        if r["rigo"]:
            comp_tip[r["rigo"]] += r["quota"]
            incarichi[r["rigo"]].add(r["commessa"])
        if r["area"]:
            comp_area[r["area"]] += r["quota"]
    return (comp_tip, {k: len(v) for k, v in incarichi.items()},
            resto_maggiore(comp_tip), comp_area, resto_maggiore(comp_area))


def eur(centesimi):
    """641280 -> '6.412,80' (formato italiano)."""
    s = "{:,.2f}".format(centesimi / 100)
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(centesimi_di_punto):
    """1972 -> '19,72'."""
    return "{:.2f}".format(centesimi_di_punto / 100).replace(".", ",")
