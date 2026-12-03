"""Einrichtungsassistent (K3): beim allerersten Start die ganze Familie in wenigen Schritten einrichten.

ZWECK:          Bundesland, Familienmitglieder (Name, Eltern/Kind, Emoji, Farbe, Passwort), Module.
VERANTWORTUNG:  NUR solange es noch keine einzige Person gibt (frische Installation) – danach antwortet der Server
                mit 403. Mindestens ein Eltern-Konto; das erste Eltern-Konto bekommt die Papa-/Admin-Rechte
                (ist_papa, Sudo-Bereich, E13). Passwörter nur als Hash. Ersetzt die einfache /einrichtung der alten App
                nicht – die bleibt als Rückweg.
ZUSAMMENSPIEL:  App: seiten/einrichtung.dart (Rahmen zeigt sie, wenn es keine Personen gibt).
GRUNDREGELN:    1 (Kalender-Modul bleibt immer an), Sicherheit.
"""

import re

from flask import jsonify
from werkzeug.security import generate_password_hash

from . import audit
from .api import _con, _daten, bp
from .regeln import RegelVerstoss

ROLLEN = ("eltern", "kind")


def noetig(con):
    return con.execute("SELECT count(*) FROM personen").fetchone()[0] == 0


@bp.get("/einrichtung")
def einrichtung_stand():
    con = _con()
    module = [dict(z) for z in con.execute("SELECT schluessel, name, aktiv, fest FROM module ORDER BY position")]
    return jsonify({"noetig": noetig(con), "module": module})


@bp.post("/einrichtung")
def einrichtung_ausfuehren():
    con = _con()
    if not noetig(con):
        raise RegelVerstoss(403, "FamilyOS ist schon eingerichtet.")
    d = _daten()
    personen = d.get("personen") or []
    if not isinstance(personen, list) or not 1 <= len(personen) <= 12:
        raise RegelVerstoss(400, "Bitte 1 bis 12 Familienmitglieder angeben.")
    namen, benutzer, zeilen = set(), set(), []
    for p in personen:
        name = str(p.get("name", "")).strip()[:40]
        rolle = p.get("rolle")
        passwort = str(p.get("passwort", ""))
        farbe = str(p.get("farbe") or "#4f8cff")
        if not name:
            raise RegelVerstoss(400, "Jedes Familienmitglied braucht einen Namen.")
        if name.lower() in namen:
            raise RegelVerstoss(400, f"Den Namen „{name}“ gibt es zweimal.")
        if rolle not in ROLLEN:
            raise RegelVerstoss(400, "Rolle: Eltern oder Kind.")
        if len(passwort) < 6:
            raise RegelVerstoss(400, f"Das Passwort für {name} braucht mindestens 6 Zeichen.")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", farbe):
            farbe = "#4f8cff"
        b = re.sub(r"[^a-z0-9]", "", name.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
                   .replace("ß", "ss")) or "person"
        while b in benutzer:
            b += "1"
        namen.add(name.lower())
        benutzer.add(b)
        zeilen.append((name, b, generate_password_hash(passwort), rolle, str(p.get("emoji") or "🙂")[:8], farbe))
    if not any(z[3] == "eltern" for z in zeilen):
        raise RegelVerstoss(400, "Mindestens eine Person muss „Eltern“ sein.")
    land = str(d.get("ferien_land") or "DE-NW")
    from .verwaltung import LAENDER
    if land not in LAENDER:
        raise RegelVerstoss(400, "Unbekanntes Bundesland.")
    erste_eltern = True
    for name, b, hash_, rolle, emoji, farbe in zeilen:
        papa = 1 if (rolle == "eltern" and erste_eltern) else 0
        if papa:
            erste_eltern = False
        con.execute("INSERT INTO personen (name, benutzername, passwort_hash, rolle, emoji, farbe, ist_papa) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)", (name, b, hash_, rolle, emoji, farbe, papa))
    con.execute("INSERT OR REPLACE INTO einstellungen VALUES ('ferien_land', ?)", (land,))
    for schluessel, an in (d.get("module") or {}).items():
        con.execute("UPDATE module SET aktiv = ? WHERE schluessel = ? AND fest = 0", (1 if an else 0, schluessel))
    # Protokoll: es ist noch niemand angemeldet → Benutzer „Einrichtung“
    con.execute("INSERT INTO historie (benutzer, aktion, objekt) VALUES ('Einrichtung', 'FamilyOS eingerichtet', ?)",
                (f"{len(zeilen)} Familienmitglieder",))
    audit.versiegeln(con)
    con.commit()
    return jsonify({"ok": True, "personen": len(zeilen)}), 201
