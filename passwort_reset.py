import sys
from werkzeug.security import generate_password_hash
import db

if len(sys.argv) != 3:
    print("Benutzung: python passwort_reset.py BENUTZERNAME NEUESPASSWORT")
    sys.exit(1)

benutzername, neu = sys.argv[1].lower(), sys.argv[2]
con = db.verbindung()
zeile = con.execute("SELECT id FROM personen WHERE benutzername = ?", (benutzername,)).fetchone()
if not zeile:
    print("Benutzer nicht gefunden.")
else:
    con.execute("UPDATE personen SET passwort_hash = ? WHERE id = ?",
                (generate_password_hash(neu), zeile["id"]))
    con.commit()
    print("Passwort geändert.")
con.close()
