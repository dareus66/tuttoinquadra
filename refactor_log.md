# Refactor log — snellimento pacchetto `tuttoinquadra`

Data: 2026-07-09 · Base: commit `77735ca` · Obiettivo: ridurre ridondanze e righe
senza alterare le funzionalità. Stop a Score di Pulizia ≥ 90 o dopo 5 tentativi.

## Verifica deterministica (eseguita a ogni tentativo)

1. **Test suite**: `pytest tests -q` → 6/6 passati.
2. **Golden output**: pipeline completa sui dati di `esempi/` eseguita due volte
   (prima esecuzione: classificazione e generazione; seconda: rilettura di
   `assegnazioni_2025.csv`). I 7 file prodotti (2 CSV, prospetto MD, TXT, PNG
   grafici, PDF con data/ID normalizzati, stdout) confrontati **byte per byte**
   con quelli del codice originale: identici.
3. **Test di equivalenza** sui rami non coperti dai dati di esempio
   (confronto diretto col codice originale estratto da git): `rigo_per` su 18
   combinazioni ambito/fascia/fase, `ripartisci` su 500 casi casuali,
   `classifica` con override_quote, prestazioni forzate, fattura senza regola,
   rigo mancante: risultati identici all'originale.

## Tentativo 1 — Score di Pulizia: 88/100 · verifica: PASS

- `classificazione.py` (−13):
  - `ripartisci`: ciclo con accumulatore → comprehension sui pesi tranne
    l'ultimo + quota finale a differenza (stessa garanzia di somma esatta).
  - `rigo_per`: costruzione chiavi con `if` annidato invece di `if/elif`
    che duplicava la chiave `ambito:fascia`; lookup con `next(...)`.
  - `classifica`: dict `comune` (numero, data, commessa, oggetto) definito una
    volta e riusato nei due `append`, eliminando i campi duplicati; `stima`
    calcolato una sola volta dopo l'if/else invece che in entrambi i rami.
- `output.py` (−23):
  - `scrivi_txt` e `scrivi_pdf`: i blocchi tabella "Tipologia" e "Aree",
    duplicati quasi riga per riga, unificati in un ciclo su tuple di blocco;
    formato a larghezza fissa definito una volta (`fmt`).
  - `scrivi_prospetto`: helper `_md(celle)` per le righe di tabella markdown;
    i rami pieno/vuoto di ogni rigo compressi in un'unica espressione.
  - `leggi_assegnazioni`: ciclo con `append` → list comprehension.
  - `scrivi_assegnazioni`: ciclo → `writerows` con generatore.

## Tentativo 2 — Score di Pulizia: 90/100 · verifica: PASS → STOP (soglia raggiunta)

- `classificazione.py` (−2): `trova_commessa` con `next(...)` al posto del
  ciclo con return anticipato.
- `cli.py` (0, ridondanza): lista `allegati` costruita in un'unica espressione
  invece di `append` ripetuti.

## Risultato

| File | Prima | Dopo | Δ |
|------|------:|-----:|--:|
| classificazione.py | 106 | 91 | −15 |
| output.py | 261 | 238 | −23 |
| cli.py | 85 | 85 | 0 |
| parsing.py, aggregazione.py, `__init__`, `__main__` | 120 | 120 | 0 (già essenziali) |
| **Totale pacchetto** | **572** | **534** | **−38 (−6,6 %)** |

Motivazione dello score 90: nessuna duplicazione strutturale residua; ulteriori
compressioni possibili (fusione delle due tabelle markdown, accorpamento delle
guardie in `parse_importo`/`parse_data`) peggiorerebbero la leggibilità senza
benefici reali, quindi il punteggio è al massimo raggiungibile per questo
codice a parità di chiarezza.
