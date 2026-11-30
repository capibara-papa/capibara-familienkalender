"""Phase E2 (29.11.2026): Alte Merker in "einstellungen" zählen – und nach 14 Tagen Zählzeit löschen.

Läuft als Benutzer-Timer familie-aufraeumen.timer (täglich 03:45). Lädt NUR db und kern_aufraeumen
(nicht app/neu_funktionen), damit es schnell und ohne Nebenwirkungen läuft.
Regeln und Sicherheit: siehe kern_aufraeumen.py. Jeder Lauf schreibt eine Zeile in daten/aufraeumen.log.

AUFRUF:  ~/familie/venv/bin/python ~/familie/app/aufraeumen.py            (zählt; löscht erst nach der Zählzeit)
         ~/familie/venv/bin/python ~/familie/app/aufraeumen.py --zaehlen  (zählt nur, löscht nie)
"""
import sys

import db
import kern_aufraeumen


def main(argv):
    con = db.verbindung()
    try:
        erg = kern_aufraeumen.aufraeumen(con, nur_zaehlen="--zaehlen" in argv)
    finally:
        con.close()
    print(erg)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
