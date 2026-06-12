"""Motore di classificazione: dalle fatture alle quote per rigo.

Le regole sono dichiarative (file JSON): pattern di parole chiave -> prestazione,
mappa prestazione+ambito+fascia -> rigo, commesse con ambito/fascia/area.
Ogni attribuzione registra la regola che l'ha generata (audit) e i casi dubbi
sono marcati STIMA o DA VERIFICARE, mai decisi in silenzio.
"""
from .parsing import normalizza


def trova_commessa(oggetto_norm, regole):
    for c in regole.get("commesse", []):
        if any(normalizza(p) in oggetto_norm for p in c["pattern"]):
            return c
    return None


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
    if fascia and fase:
        chiavi.append("%s:%s:%s" % (ambito, fascia, fase))
        chiavi.append("%s:%s" % (ambito, fascia))
    elif fascia:
        chiavi.append("%s:%s" % (ambito, fascia))
    chiavi += [ambito, "*"]
    for k in chiavi:
        if k in voci:
            return voci[k]
    return None


def ripartisci(importo, pesi):
    """Ripartisce centesimi secondo pesi; l'ultima quota assorbe il resto
    cosi' la somma coincide sempre con l'importo di partenza."""
    totale_pesi = sum(pesi)
    quote, assegnato = [], 0
    for i, peso in enumerate(pesi):
        if i == len(pesi) - 1:
            quote.append(importo - assegnato)
        else:
            q = int(round(importo * peso / totale_pesi))
            quote.append(q)
            assegnato += q
    return quote


def classifica(fatture, regole):
    """Produce le righe di assegnazione: una per (fattura, prestazione)."""
    righe = []
    for f in fatture:
        ogg = normalizza(f["oggetto"])
        commessa = trova_commessa(ogg, regole)
        flags_commessa = list((commessa or {}).get("flags", []))
        chiave = commessa["chiave"] if commessa else "senza-commessa-%s" % f["numero"]

        override = regole.get("override_quote", {}).get(f["numero"])
        if override:
            voci = [(o["prestazione"], o.get("nota", "override")) for o in override]
            quote = ripartisci(f["importo"], [o["peso"] for o in override])
            stima = len(voci) > 1
        else:
            forzate = (commessa or {}).get("prestazioni_forzate")
            if forzate:
                voci = [(p, "prestazioni_forzate (commessa %s)" % chiave) for p in forzate]
            else:
                voci = [(p, "pattern: '%s'" % pat) for p, pat in trova_prestazioni(ogg, regole)]
            if not voci:
                righe.append(dict(numero=f["numero"], data=f["data"], commessa=chiave,
                                  prestazione="?", quota=f["importo"], rigo="", area="",
                                  regola="nessuna regola applicabile",
                                  flag="DA VERIFICARE", oggetto=f["oggetto"]))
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
            righe.append(dict(numero=f["numero"], data=f["data"], commessa=chiave,
                              prestazione=prestazione, quota=quota, rigo=rigo,
                              area=area, regola=regola, flag="|".join(flags),
                              oggetto=f["oggetto"]))
    return righe
