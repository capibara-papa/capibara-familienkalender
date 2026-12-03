from datetime import date, timedelta
import requests
import db
import kern_abgleich  # E1: nur bei echten Änderungen schreiben
import kern_einstellungen as K  # D1: Einstellungen nur hier lesen

BASIS = "https://openholidaysapi.org/"
ARTEN = (("ferien", "SchoolHolidays"), ("feiertag", "PublicHolidays"))


def laender():
    con = db.verbindung()
    liste = {K.ferienland(con=con)}
    for z in con.execute("SELECT DISTINCT ferien_land FROM personen "
                         "WHERE ferien_land IS NOT NULL AND ferien_land != ''").fetchall():
        liste.add(z["ferien_land"])
    con.close()
    return sorted(liste)


def lade(land, art, endpunkt):
    von = date.today() - timedelta(days=60)
    bis = date.today() + timedelta(days=700)
    r = requests.get(BASIS + endpunkt, timeout=30, params={
        "countryIsoCode": "DE", "subdivisionCode": land,
        "validFrom": von.isoformat(), "validTo": bis.isoformat(),
        "languageIsoCode": "DE"})
    r.raise_for_status()
    zeilen = []
    for e in r.json():
        namen = e.get("name") or []
        name = next((n["text"] for n in namen if n.get("language") == "DE"),
                    namen[0]["text"] if namen else "Ferien")
        zeilen.append((land, name, e["startDate"], e["endDate"], art))
    if not zeilen:   # 29.11.2026 (Team-Fund E4): leere Antwort des Dienstes darf die vorhandenen Ferien nicht löschen
        print(f"{land} {art}: leere Antwort – vorhandene Einträge bleiben.")
        return 0
    con = db.verbindung()
    if kern_abgleich.ferien_ersetzen(con, land, art, zeilen):   # E1: nur bei echten Änderungen schreiben
        con.commit()
    con.close()
    return len(zeilen)


def lade_land(land):
    return sum(lade(land, art, ep) for art, ep in ARTEN)


def alle_aktualisieren():
    for land in laender():
        for art, ep in ARTEN:
            try:
                print(f"{land} {art}: {lade(land, art, ep)} Einträge geladen.")
            except Exception as e:
                print(f"{land} {art}: Fehler ({str(e)[:120]})")


if __name__ == "__main__":
    alle_aktualisieren()
