"""Bereich ideen – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
from flask import abort
from flask import flash as _flash
from flask import redirect as _redirect
from flask import render_template
from flask import request
from flask_login import current_user
from flask_login import login_required
from neu_funktionen import (_nur_eltern)  # noqa: E501
# --- Ende der automatischen Importe ---

# ---------------------------------------------------------------------------
# 9. Ideen-Kasten (Wünsche an Papa, mit Stand und Antwort)
# ---------------------------------------------------------------------------

@A.app.route("/ideen")
@login_required
def neu_ideen():
    return render_template("neu_ideen.html", eltern=current_user.ist_eltern)


# ---------------------------------------------------------------------------
# test003 (Wunsch 16.11.): „Ideen für Claude“ – Eltern schreiben Ideen (auf Wunsch mit Bild) hinein. Claude liest die
# Liste zu Beginn jeder Arbeitssitzung (Tabelle claude_ideen), setzt den Stand und schreibt eine Antwort zurück.
# ---------------------------------------------------------------------------
IDEE_STAENDE = {"neu": "🆕 neu", "gelesen": "👀 gelesen", "arbeit": "🔧 in Arbeit", "frage": "❓ Rückfrage",
                "erledigt": "✅ erledigt", "verworfen": "🚫 verworfen"}


def _ideen_tabelle(con):
    con.execute("CREATE TABLE IF NOT EXISTS claude_ideen (id INTEGER PRIMARY KEY AUTOINCREMENT, von INTEGER, text TEXT NOT NULL, "
                "bild INTEGER NOT NULL DEFAULT 0, wichtig INTEGER NOT NULL DEFAULT 0, stand TEXT NOT NULL DEFAULT 'neu', "
                "antwort TEXT, erstellt TEXT NOT NULL DEFAULT (datetime('now','localtime')), geaendert TEXT, gesehen INTEGER NOT NULL DEFAULT 1)")


try:   # gleich beim Start anlegen, damit Claudes Werkzeug die Liste immer lesen kann
    _c = db.verbindung()
    _ideen_tabelle(_c)
    if "claude_gelesen" not in [z[1] for z in _c.execute("PRAGMA table_info(claude_ideen)")]:   # 17.11.: wann Claude sie las
        _c.execute("ALTER TABLE claude_ideen ADD COLUMN claude_gelesen TEXT")
    _c.commit()
    _c.close()
except Exception:
    pass


def _ideen_ordner():
    from pathlib import Path
    p = Path.home() / "familie" / "daten" / "claude_ideen"
    p.mkdir(parents=True, exist_ok=True)
    return p


@A.app.route("/claude-ideen", methods=["GET", "POST"])
@login_required
def neu_claude_ideen():
    _nur_eltern()
    con = db.verbindung()
    _ideen_tabelle(con)
    if request.method == "POST":
        aktion = request.form.get("aktion", "neu")
        if aktion == "neu":
            text = (request.form.get("text") or "").strip()[:4000]
            if not text:
                _flash("Bitte die Idee aufschreiben.")
            else:
                iid = con.execute("INSERT INTO claude_ideen (von, text, wichtig) VALUES (?, ?, ?)",
                                  (current_user.id, text, 1 if request.form.get("wichtig") else 0)).lastrowid
                datei = request.files.get("bild")
                if datei and datei.filename:
                    try:
                        from PIL import Image, ImageOps
                        img = ImageOps.exif_transpose(Image.open(datei.stream)).convert("RGB")
                        img.thumbnail((1600, 1600))
                        img.save(_ideen_ordner() / f"{iid}.jpg", "JPEG", quality=85)
                        con.execute("UPDATE claude_ideen SET bild = 1 WHERE id = ?", (iid,))
                    except Exception:
                        _flash("Das Bild konnte nicht gelesen werden – die Idee ist trotzdem gespeichert.")
                _flash("Danke! Ich schaue mir die Idee beim nächsten Mal an.")
        elif aktion == "gesehen":
            con.execute("UPDATE claude_ideen SET gesehen = 1")
        elif aktion == "loeschen":
            iid = request.form.get("id", "")
            if iid.isdigit():
                con.execute("DELETE FROM claude_ideen WHERE id = ? AND stand IN ('neu', 'gelesen')", (int(iid),))
                (_ideen_ordner() / f"{int(iid)}.jpg").unlink(missing_ok=True)
                _flash("Idee zurückgezogen.")
        elif aktion == "nachtrag":
            iid, text = request.form.get("id", ""), (request.form.get("text") or "").strip()[:2000]
            if iid.isdigit() and text:
                z = con.execute("SELECT text FROM claude_ideen WHERE id = ?", (int(iid),)).fetchone()
                if z:
                    con.execute("UPDATE claude_ideen SET text = ?, stand = 'neu', claude_gelesen = NULL, "
                                "geaendert = datetime('now','localtime') WHERE id = ?",
                                (z["text"] + "\n\n➕ Nachtrag: " + text, int(iid)))
                    _flash("Nachtrag gespeichert – die Idee steht wieder auf „neu“.")
        con.commit()
        con.close()
        return _redirect("/claude-ideen")
    ideen = [dict(z) for z in con.execute(
        "SELECT i.*, p.name AS pname, p.emoji AS pemoji FROM claude_ideen i LEFT JOIN personen p ON p.id = i.von "
        "ORDER BY CASE i.stand WHEN 'frage' THEN 0 WHEN 'neu' THEN 1 WHEN 'gelesen' THEN 2 WHEN 'arbeit' THEN 3 ELSE 4 END, i.id DESC")]
    ungesehen = sum(1 for i in ideen if not i["gesehen"])
    con.close()
    return render_template("neu_claude_ideen.html", ideen=ideen, staende=IDEE_STAENDE, ungesehen=ungesehen)


@A.app.route("/claude-ideen/<int:iid>.jpg")
@login_required
def neu_claude_idee_bild(iid):
    from flask import send_file
    _nur_eltern()
    p = _ideen_ordner() / f"{iid}.jpg"
    if not p.is_file():
        abort(404)
    return send_file(p, mimetype="image/jpeg")


def claude_ideen_neu_beantwortet():
    """Für das Menü: Zahl der Antworten von Claude, die noch nicht angesehen wurden (nur Eltern)."""
    try:
        if not current_user.is_authenticated or not current_user.ist_eltern:
            return 0
        con = db.verbindung()
        _ideen_tabelle(con)
        n_ = con.execute("SELECT count(*) FROM claude_ideen WHERE gesehen = 0").fetchone()[0]
        con.close()
        return n_
    except Exception:
        return 0


A.app.jinja_env.globals.update(claude_ideen_neu_beantwortet=claude_ideen_neu_beantwortet)
