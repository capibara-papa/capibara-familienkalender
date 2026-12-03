import app

n = app.erinnerungen_versenden()
if n:
    print(f"{n} Erinnerung(en) ans Handy geschickt.")

# Schritt 193: überfällige Aufgaben - Nachrichten an Kind und Eltern
m = app.mahnung_versenden()
if m:
    print(f"{m} Mahnung(en) geschickt.")

# 21.11.2026 (Wunsch): WebUntis-Hausaufgaben – am Vortag ab 17 Uhr je Hausaufgabe einmal (Empfänger je Kind unter /webuntis)
try:
    if app.ntfy_einstellungen()["aktiv"]:
        import webuntis
        h = webuntis.ha_erinnern(app.ntfy_senden, app.ntfy_kanaele())
        if h:
            print(f"{h} Hausaufgaben-Erinnerung(en) geschickt.")
except Exception as e:   # Erinnerungen dürfen die übrigen Nachrichten nie aufhalten
    print(f"Hausaufgaben-Erinnerung: Fehler ({str(e)[:120]})")

# 29.11.2026: 🚗 „Jetzt losfahren!“ – kurz vor der Abfahrt zu Terminen mit Fahrzeit (bereich_losfahren.py)
try:
    import neu_funktionen  # noqa: F401  (lädt alle Bereiche, auch Wegzeiten und Fahrzeit-Regeln)
    import bereich_losfahren
    lf = bereich_losfahren.losfahren_versenden()
    if lf:
        print(f"{lf} Losfahren-Nachricht(en) geschickt.")
except Exception as e:
    print(f"Jetzt losfahren: Fehler ({str(e)[:120]})")
