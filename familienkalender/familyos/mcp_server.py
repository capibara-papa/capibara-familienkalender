"""FamilyOS-MCP-Server (J1/J3, Stufe S8): Claude bedient FamilyOS über das Model Context Protocol.

ZWECK:          Werkzeuge für Termine, Aufgaben/Punkte, Müll, Essensplan, Einkauf, Packliste, Systemzustand,
                Protokoll und die „Ideen & Wünsche“ der Familie.
VERANTWORTUNG:  - Läuft auf dem Pi (Start vom PC über SSH: werkzeuge/mcp_start.sh), spricht MCP über stdin/stdout
                  (eine JSON-RPC-Nachricht je Zeile). Nur Python-Bordmittel – keine Zusatzpakete.
                - Alles geht über die normale FamilyOS-Schnittstelle (nie direkt in die Datenbank) mit dem
                  MCP-Schlüssel → es gelten ALLE Grundregeln und Rechte (handelt als Papa), jede Aktion steht mit
                  „(über MCP)“ im Protokoll. Ausgeschaltet oder falscher Schlüssel → nichts geht.
                - Schlüssel aus der Datei ~/.config/familyos/mcp_token (Rechte 600), nie im Programmcode.
                - Kein Zugang zum Sudo-Bereich (der braucht Papas PIN in einer echten Sitzung).
ZUSAMMENSPIEL:  api.py (_mcp_person, Kopf „X-FamilyOS-MCP“), sudo.py (Schlüssel erzeugen, an/aus).
GRUNDREGELN:    1–8 über die Schnittstelle; Sicherheit (W18: kein offener Zugang im Heimnetz).
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VERSION = "1.0"
PROTOKOLL = "2025-06-18"
URL = os.environ.get("FAMILYOS_URL", "http://127.0.0.1:8000").rstrip("/") + "/api/v1"


def _schluessel():
    datei = Path(os.environ.get("FAMILYOS_MCP_TOKEN_DATEI") or Path.home() / ".config" / "familyos" / "mcp_token")
    try:
        return datei.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def api(methode, pfad, daten=None, parameter=None):
    """Ein Aufruf der FamilyOS-Schnittstelle → (Statuscode, JSON)."""
    adresse = URL + pfad + (("?" + urllib.parse.urlencode(parameter)) if parameter else "")
    koerper = None if daten is None else json.dumps(daten).encode("utf-8")
    anfrage = urllib.request.Request(adresse, data=koerper, method=methode, headers={
        "X-FamilyOS-MCP": _schluessel(), "X-FamilyOS": "1", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(anfrage, timeout=20) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except ValueError:
            return e.code, {"fehler": str(e)}
    except Exception as e:
        return 0, {"fehler": f"FamilyOS nicht erreichbar: {e}"}


def _p(art, beschreibung, **weiteres):
    return {"type": art, "description": beschreibung, **weiteres}


# Name → (Beschreibung, Eingabeschema, Ausführung)
WERKZEUGE = {
    "get_people": ("Alle Familienmitglieder (id, Name, Rolle) – für Personen-IDs in anderen Werkzeugen.",
                   {}, lambda a: api("GET", "/personen")),
    "get_calendar_events": (
        "Termine im Zeitraum (höchstens 62 Tage; Standard: gestern bis +13 Tage).",
        {"von": _p("string", "Startdatum JJJJ-MM-TT"), "bis": _p("string", "Enddatum JJJJ-MM-TT")},
        lambda a: api("GET", "/termine", parameter={k: a[k] for k in ("von", "bis") if a.get(k)})),
    "create_calendar_event": (
        "Termin eintragen (Kinder-Termin-Gesetz und alle Regeln gelten; handelt als Papa).",
        {"titel": _p("string", "Titel"), "datum": _p("string", "JJJJ-MM-TT"),
         "von": _p("string", "Beginn HH:MM"), "bis": _p("string", "Ende HH:MM"),
         "ganztaegig": _p("boolean", "ganztägig"),
         "personen": _p("array", "Personen-IDs (leer = Familie)", items={"type": "integer"}),
         "ort": _p("string", "Ort (optional)")},
        lambda a: api("POST", "/termine", a), ["titel", "datum"]),
    "get_next_trash_pickups": ("Nächste Müll-Abfuhren (MüllALARM).", {},
                               lambda a: api("GET", "/muell/naechste")),
    "get_tasks_and_points": ("Aufgaben mit Ampel und Punkten (optional einer Person).",
                             {"person_id": _p("integer", "Person (optional)")},
                             lambda a: api("GET", "/aufgaben",
                                           parameter={"person_id": a["person_id"]} if a.get("person_id") else None)),
    "complete_task": ("Aufgabe als erledigt abhaken (gibt Punkte).",
                      {"aufgabe_id": _p("integer", "ID der Aufgabe")},
                      lambda a: api("POST", f"/aufgaben/{int(a['aufgabe_id'])}/erledigt", {}), ["aufgabe_id"]),
    "get_meal_plan": ("Essensplan der nächsten zwei Wochen.", {}, lambda a: api("GET", "/essen/plan")),
    "get_shopping_list": ("Einkaufsliste.", {}, lambda a: api("GET", "/einkauf")),
    "add_shopping_items": ("Dinge auf die Einkaufsliste setzen (Mengen wie „2 Liter Milch“ gehen).",
                           {"items": _p("array", "Einträge", items={"type": "string"})},
                           lambda a: api("POST", "/einkauf", {"texte": a.get("items") or [], "quelle": "Claude"}),
                           ["items"]),
    "get_school_packlist": ("Schul-Packliste (heute bzw. ab 14 Uhr für morgen).", {},
                            lambda a: api("GET", "/schule/packliste")),
    "get_system_diagnostics": ("Zustand des Raspberry Pi (Temperatur, Speicher, Wächter-Prüfungen).", {},
                               lambda a: api("GET", "/system/zustand")),
    "get_audit_log": ("Letzte Einträge des Protokolls (wer hat was geändert).",
                      {"anzahl": _p("integer", "Anzahl (1–500, Standard 50)")},
                      lambda a: api("GET", "/protokoll", parameter={"anzahl": int(a.get("anzahl") or 50)})),
    "get_feature_requests": ("Ideen & Wünsche der Familie für FamilyOS (für die Wartung lesen).", {},
                             lambda a: api("GET", "/ideen")),
    "set_feature_request": ("Stand/Antwort einer Idee setzen (neu, gelesen, in_arbeit, umgesetzt, abgelehnt).",
                            {"id": _p("integer", "ID der Idee"), "status": _p("string", "neuer Stand"),
                             "antwort": _p("string", "Antwort an die Familie")},
                            lambda a: api("PATCH", f"/ideen/{int(a['id'])}",
                                          {k: a[k] for k in ("status", "antwort") if k in a}), ["id"]),
}


def werkzeug_liste():
    liste = []
    for name, (beschreibung, felder, _, *pflicht) in WERKZEUGE.items():
        liste.append({"name": name, "description": beschreibung,
                      "inputSchema": {"type": "object", "properties": felder,
                                      "required": pflicht[0] if pflicht else []}})
    return liste


def aufrufen(name, argumente):
    if name not in WERKZEUGE:
        return {"content": [{"type": "text", "text": f"Unbekanntes Werkzeug: {name}"}], "isError": True}
    _, _, ausfuehren, *pflicht = WERKZEUGE[name]
    fehlt = [p for p in (pflicht[0] if pflicht else []) if p not in (argumente or {})]
    if fehlt:
        return {"content": [{"type": "text", "text": f"Es fehlt: {', '.join(fehlt)}"}], "isError": True}
    try:
        code, daten = ausfuehren(argumente or {})
    except (ValueError, TypeError) as e:
        return {"content": [{"type": "text", "text": f"Ungültige Angabe: {e}"}], "isError": True}
    text = json.dumps(daten, ensure_ascii=False, indent=1)[:60000]
    return {"content": [{"type": "text", "text": text}], "isError": not (200 <= code < 300)}


def verarbeiten(nachricht):
    """Eine JSON-RPC-Nachricht → Antwort (oder None bei Benachrichtigungen)."""
    methode, nr = nachricht.get("method"), nachricht.get("id")
    if nr is None:
        return None  # Benachrichtigung (z. B. notifications/initialized)
    if methode == "initialize":
        version = (nachricht.get("params") or {}).get("protocolVersion") or PROTOKOLL
        ergebnis = {"protocolVersion": version, "capabilities": {"tools": {}},
                    "serverInfo": {"name": "familyos", "version": VERSION},
                    "instructions": "FamilyOS-Familienkalender. Alle Regeln gelten; Aktionen werden protokolliert."}
    elif methode == "ping":
        ergebnis = {}
    elif methode == "tools/list":
        ergebnis = {"tools": werkzeug_liste()}
    elif methode == "tools/call":
        p = nachricht.get("params") or {}
        ergebnis = aufrufen(p.get("name"), p.get("arguments") or {})
    else:
        return {"jsonrpc": "2.0", "id": nr, "error": {"code": -32601, "message": f"Unbekannte Methode: {methode}"}}
    return {"jsonrpc": "2.0", "id": nr, "result": ergebnis}


def main():
    for zeile in sys.stdin:
        zeile = zeile.strip()
        if not zeile:
            continue
        try:
            antwort = verarbeiten(json.loads(zeile))
        except ValueError:
            antwort = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Ungültiges JSON"}}
        if antwort is not None:
            sys.stdout.write(json.dumps(antwort, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
