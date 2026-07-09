"""Motore di classificazione: dalle fatture alle quote per rigo.

Le regole sono dichiarative (file JSON): pattern di parole chiave -> prestazione,
mappa prestazione+ambito+fascia -> rigo, commesse con ambito/fascia/area.
Ogni attribuzione registra la regola che l'ha generata (audit) e i casi dubbi
sono marcati STIMA o DA VERIFICARE, mai decisi in silenzio.
"""
from .parsing import normalizza


def trova_commessa(oggetto_norm, regole):
    return next((c for c in regole.get("commesse", [])
                 if any(normalizza(p) in oggetto_norm for p in c["pattern"])), None)


def trova_prestazioni(oggetto_norm, regole):
    """Ritorna [(id_prestazione, pattern_che_ha_attivato)] senza duplicati."""
    trovate = []
    for p in regole["prestazioni"]:
        for pat in p["pattern"]:
            if normalizza(pat) in oggetto_norm:
                trovate.append((p["id"], pat))
                break
    return trovate


def rigo_per(prestazione, commessa, mappa):
    """Risolve il rigo con la chiave piu' specifica: ambito:fascia:fase,
    ambito:fascia, ambito, *."""
    voci = mappa.get(prestazione, {})
    ambito = commessa["ambito"] if commessa else "privata"
    fascia = (commessa or {}).get("fascia")
    fase = (commessa or {}).get("fase")
    chiavi = []
    if fascia:
        if fase:
            chiavi.append("%s:%s:%s" % (ambito, fascia, fase))
        chiavi.append("%s:%s" % (ambito, fascia))
    chiavi += [ambito, "*"]
    return next((voci[k] for k in chiavi if k in voci), None)


def ripartisci(importo, pesi):
    """Ripartisce centesimi secondo pesi; l'ultima quota assorbe il resto
    cosi' la somma coincide sempre con l'importo di partenza."""
    totale_pesi = sum(pesi)
    quote = [int(round(importo * peso / totale_pesi)) for peso in pesi[:-1]]
    return quote + [importo - sum(quote)]


def classifica(fatture, regole):
    """Produce le righe di assegnazione: una per (fattura, prestazione)."""
    righe = []
    for f in fatture:
        ogg = normalizza(f["oggetto"])
        commessa = trova_commessa(ogg, regole)
        flags_commessa = list((commessa or {}).get("flags", []))
        chiave = commessa["chiave"] if commessa else "senza-commessa-%s" % f["numero"]
        comune = dict(numero=f["numero"], data=f["data"], commessa=chiave,
                      oggetto=f["oggetto"])

        override = regole.get("override_quote", {}).get(f["numero"])
        if override:
            voci = [(o["prestazione"], o.get("nota", "override")) for o in override]
            quote = ripartisci(f["importo"], [o["peso"] for o in override])
        else:
            forzate = (commessa or {}).get("prestazioni_forzate")
            if forzate:
                voci = [(p, "prestazioni_forzate (commessa %s)" % chiave) for p in forzate]
            else:
                voci = [(p, "pattern: '%s'" % pat) for p, pat in trova_prestazioni(ogg, regole)]
            if not voci:
                righe.append(dict(comune, prestazione="?", quota=f["importo"], rigo="",
                                  area="", regola="nessuna regola applicabile",
                                  flag="DA VERIFICARE"))
                continue
            quote = ripartisci(f["importo"], [1] * len(voci))
        stima = len(voci) > 1

        for (prestazione, regola), quota in zip(voci, quote):
            rigo = rigo_per(prestazione, commessa, regole["mappa_righi"])
            area = regole.get("aree_per_prestazione", {}).get(
                prestazione, (commessa or {}).get("area", ""))
            flags = list(flags_commessa)
            if stima:
                flags.append("STIMA")
            if rigo is None:
                rigo, flags = "", flags + ["DA VERIFICARE"]
            righe.append(dict(comune, prestazione=prestazione, quota=quota, rigo=rigo,
                              area=area, regola=regola, flag="|".join(flags)))
    return righe
