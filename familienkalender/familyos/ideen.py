"""Ideen & Wünsche für FamilyOS (K10): die Familie schreibt auf, was FamilyOS noch können soll.

ZWECK:          Angemeldete Familienmitglieder legen Ideen an; Claude liest sie bei der Wartung (MCP-Werkzeug
                get_feature_requests) und setzt Stand und Antwort. Eltern bekommen eine Handy-Nachricht bei neuen Ideen.
VERANTWORTUNG:  Tabelle feature_requests (Migration v11). Nur mit Anmeldung („passwortgeschützt“). Löschen: eigene
                Ideen oder Eltern. Stand/Antwort ändern: nur mit Verwaltungsrecht (Eltern) bzw. über MCP.
ZUSAMMENSPIEL:  App: seiten/vorschlaege.dart (Abschnitt „Ideen & Wünsche“); mcp.py.
GRUNDREGELN:    3 (Löschen nur eigene/Eltern), 5 (Protokoll).
"""

from flask import g, jsonify

from . import regeln
from .api import _con, _daten, _eltern_ids, _protokoll, _push_an, angemeldet, bp
from .regeln import RegelVerstoss

STAENDE = ("neu", "gelesen", "in_arbeit", "umgesetzt", "abgelehnt")


def liste(con, nur_offen=False):
    sql = ("SELECT f.*, p.name AS person, p.emoji AS emoji FROM feature_requests f "
           "LEFT JOIN personen p ON p.id = f.person_id")
    if nur_offen:
        sql += " WHERE f.status IN ('neu', 'gelesen', 'in_arbeit')"
    return [dict(z) for z in con.execute(sql + " ORDER BY f.id DESC")]


def setzen(con, iid, status=None, antwort=None, wer="Eltern"):
    if con.execute("SELECT 1 FROM feature_requests WHERE id = ?", (iid,)).fetchone() is None:
        raise RegelVerstoss(404, "Idee nicht gefunden.")
    if status is not None:
        if status not in STAENDE:
            raise RegelVerstoss(400, "Stand: " + ", ".join(STAENDE))
        con.execute("UPDATE feature_requests SET status = ?, geaendert = datetime('now','localtime') WHERE id = ?",
                    (status, iid))
    if antwort is not None:
        con.execute("UPDATE feature_requests SET antwort = ?, geaendert = datetime('now','localtime') WHERE id = ?",
                    (str(antwort).strip()[:1000], iid))
    con.commit()


def _json(z, ich):
    eltern = ich["rolle"] == "eltern"
    return {"id": z["id"], "text": z["text"], "status": z["status"], "antwort": z["antwort"] or "",
            "zeit": z["zeit"], "person": z["person"] or "?", "emoji": z["emoji"] or "🙂",
            "eigen": z["person_id"] == ich["id"], "darf_loeschen": z["person_id"] == ich["id"] or eltern}


@bp.get("/ideen")
@angemeldet
def ideen_liste():
    return jsonify([_json(z, g.ich) for z in liste(_con())])


@bp.post("/ideen")
@angemeldet
def idee_neu():
    text = str(_daten().get("text", "")).strip()
    if not 3 <= len(text) <= 1000:
        raise RegelVerstoss(400, "Bitte die Idee in 3 bis 1000 Zeichen beschreiben.")
    con = _con()
    con.execute("INSERT INTO feature_requests (person_id, text) VALUES (?, ?)", (g.ich["id"], text))
    con.commit()
    _protokoll("idee_eingereicht", neu=text[:200])
    eltern = [p for p in _eltern_ids(con) if p != g.ich["id"]]
    if eltern:
        try:
            _push_an(eltern, "💡 Neue Idee für FamilyOS", f"{g.ich['name']}: {text[:200]}")
        except Exception:
            pass  # Handy-Nachricht ist nur ein Zusatz
    return ideen_liste(), 201


@bp.patch("/ideen/<int:iid>")
@angemeldet
def idee_setzen(iid):
    con = _con()
    if not regeln.darf(con, g.ich, "einstellungen_verwalten"):
        raise RegelVerstoss(403, "Den Stand einer Idee ändern nur Eltern.")
    d = _daten()
    setzen(con, iid, d.get("status"), d.get("antwort"))
    _protokoll("idee_geaendert", objekt=str(iid), neu=str(d.get("status") or ""))
    return ideen_liste()


@bp.delete("/ideen/<int:iid>")
@angemeldet
def idee_loeschen(iid):
    con = _con()
    z = con.execute("SELECT * FROM feature_requests WHERE id = ?", (iid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Idee nicht gefunden.")
    if z["person_id"] != g.ich["id"] and g.ich["rolle"] != "eltern":
        raise RegelVerstoss(403, "Löschen dürfen nur, wer die Idee hatte, oder Eltern.")
    con.execute("DELETE FROM feature_requests WHERE id = ?", (iid,))
    con.commit()
    _protokoll("idee_geloescht", objekt=z["text"][:100])
    return ideen_liste()
