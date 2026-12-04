"""Prepara le attività di Strava per le pagine in data/attivita.json.

- Legge data/strava_attivita.jsonl (scritto da strava_sync.py). Tutte le attività passano da
  Strava, anche quelle senza orologio: si inseriscono come attività manuali nell'app.
- Scrive data/attivita.json: una lista di attività ordinate per data, con numeri e non testi
  (durate in secondi, distanze in metri, ritmo in secondi al km).
- Il piano non viene letto: l'unico legame è numero_piano, preso dal titolo ("10/153" -> 10).
- Le corse con più di un giro (lap) su Strava hanno anche "giri": distanza, tempo e ritmo di
  ogni giro. Se su Strava c'è un giro solo, i "giri" sono i parziali al km che Strava calcola
  dal GPS, e "giri_da" vale "parziali". Senza giri né parziali il campo non c'è.
"""

import json
import os
import re
import sys
from pathlib import Path

# Cartella dei dati: data/ nella cartella da cui si lancia lo script, o il percorso in STRAVA_DATI.
DATA = Path(os.environ.get("STRAVA_DATI", "data")).resolve()
JSONL = DATA / "strava_attivita.jsonl"
OUT = DATA / "attivita.json"

SPORT_A_PIEDI = {"Run", "TrailRun", "VirtualRun", "Walk", "Hike"}
NUMERO_PIANO = re.compile(r"^\s*(\d+)/\d+\b")


def numero_piano(nome):
    match = NUMERO_PIANO.match(nome or "")
    return int(match.group(1)) if match else None


def ritmo(sport, distanza_m, tempo_s):
    if sport not in SPORT_A_PIEDI or not distanza_m or not tempo_s:
        return None
    return round(tempo_s / (distanza_m / 1000))


def giri(laps):
    """I giri di Strava in metri e secondi; None se ce n'è al massimo uno, perché non dice niente di più."""
    out = [{"distanza_m": round(g.get("distance") or 0), "tempo_s": g.get("moving_time"),
            "ritmo_s_km": ritmo("Run", g.get("distance"), g.get("moving_time"))}
           for g in laps or []]
    return out if len(out) > 1 else None


def giri_o_parziali(laps, parziali):
    """I giri, o i parziali al km se i giri non dicono niente: (giri, "parziali" o None)."""
    g = giri(laps)
    if g:
        return g, None
    p = giri([x for x in parziali or [] if x.get("distance")])
    return (p, "parziali") if p else (None, None)


def attivita(id, data, ora, nome, sport, distanza_m, tempo_movimento_s, tempo_totale_s,
             dislivello_m, fc_media, fc_max, laps=None, parziali=None):
    a = {
        "id": id,
        "data": data,
        "ora": ora,
        "nome": nome,
        "numero_piano": numero_piano(nome),
        "sport": sport,
        "distanza_m": round(distanza_m) if distanza_m is not None else None,
        "tempo_movimento_s": tempo_movimento_s,
        "tempo_totale_s": tempo_totale_s,
        "ritmo_s_km": ritmo(sport, distanza_m, tempo_movimento_s),
        "dislivello_m": round(dislivello_m) if dislivello_m is not None else None,
        "fc_media": round(fc_media) if fc_media is not None else None,
        "fc_max": round(fc_max) if fc_max is not None else None,
    }
    g, da = giri_o_parziali(laps, parziali)
    if g:
        a["giri"] = g
    if da:
        a["giri_da"] = da
    return a


def da_strava():
    with JSONL.open(encoding="utf-8") as f:
        for a in (json.loads(line) for line in f if line.strip()):
            local = a["start_date_local"]  # ora locale, anche se finisce con "Z"
            yield attivita(
                a["id"], local[:10], local[11:16], a.get("name", ""), a.get("sport_type"),
                a.get("distance"), a.get("moving_time"), a.get("elapsed_time"),
                a.get("total_elevation_gain"), a.get("average_heartrate"), a.get("max_heartrate"),
                a.get("laps"), a.get("splits_metric"),
            )


def main():
    tutte = list(da_strava())
    tutte.sort(key=lambda a: (a["data"], a["ora"] or ""))
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(tutte, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Attività in {OUT}: {len(tutte)}")


if __name__ == "__main__":
    sys.exit(main())
