"""
bereich_sprache.py – 🔊 Sprache & Töne am Wandbildschirm (26.11.2026, Wunsch Papa).

ZWECK:   Der Wandbildschirm spricht – mit 6 eigenen Stimmen im Stil bekannter Film-KIs (keine echten Schauspielerstimmen,
         keine Figuren 1:1): 🔴 Schwarm (frech), 🟡 Butler (höflich), 🔵 Nova (Raumschiff-Computer), 👁 Argus (Kamera-Auge),
         🟢 Agent (Code-Regen), 🤖 Pixel (kleiner Roboter). Jede Stimme hat eine eigene Animation (static/sprache.js),
         8 × 8 cm am rechten Rand leicht unten.
ANLÄSSE (einzeln schaltbar, eine Stelle im Menü: /sprache-toene):
         begruessung  – beim Anmelden am Wandbildschirm
         erinnerungen – beim Anmelden: was heute noch ansteht, Hausaufgaben für morgen
         tests        – beim Anmelden: Sirene + „Achtung … los, lernen!“, wenn in den nächsten Tagen ein Test/eine Arbeit ansteht
         kacheln      – Countdown-Kachel antippen (Urlaub: Meeresrauschen, Geburtstag: Fanfare …)
         spiele       – Lob/Sprüche nach einem Spiel
         petzen       – Kind tippt auf einen Bereich, der nur für Eltern ist („Soll ich petzen gehen?“)
TECHNIK: Sprache entsteht offline mit Piper (~/ansage/venv, Stimmen in ~/ansage/stimmen, Lizenzen: thorsten/kerstin CC0,
         ramona/karlsson/eva_k M-AILABS, mls CC-BY 4.0) und wird mit sox verfremdet. Fertige Sätze liegen im Zwischenspeicher
         ~/ansage/cache (die neuesten 600). Gesprochen wird NUR am Wandbildschirm (localhost), nie in der Ruhezeit.
         Probehören geht auf jedem angemeldeten Gerät.
"""
import hashlib as _hashlib
import random as _random
import re as _re
import subprocess as _subprocess
import threading as _threading
from datetime import date as _date
from datetime import datetime as _datetime
from datetime import timedelta as _timedelta
from pathlib import Path as _Pfad

import app as A
import db
import kern_einstellungen as K  # D1: Einstellungen nur hier lesen
import kern_termine as KT  # D3: Termine eines Zeitraums nur hier lesen
from flask import abort, jsonify, render_template, request, send_file, session
from flask import redirect as _redirect
from flask_login import current_user, login_required

import os as _os  # noqa: E402
import pwd as _pwd  # noqa: E402
# echter Benutzerordner (die Prüfkopie verbiegt HOME) – wie familyos/ansage.py: FAMILYOS_ANSAGE oder ~/ansage
ORDNER = _Pfad(_os.environ.get("FAMILYOS_ANSAGE") or (_Pfad(_pwd.getpwuid(_os.getuid()).pw_dir) / "ansage"))
CACHE = ORDNER / "cache"
GERAEUSCHE = ORDNER / "geraeusche"
PIPER = ORDNER / "venv" / "bin" / "python"

# ---------------------------------------------------------------------------------------------------- die 6 Stimmen
STIMMEN = {
    "schwarm":   {"name": "Schwarm", "emoji": "🔴", "art": "KI-Mädchen – kühl, digital und ganz schön frech",
               # 26.11.2026 (Papas Anleitung „Schwarm-Sounddesign“): eva_k + ffmpeg-Kette (+4 % Tonhöhe bei gleichem Tempo,
               # Bandpass 180 Hz–7,5 kHz, Präsenz 3,2 kHz, metallischer Korridor-Hall) – gleich wie ~/ansage/schwarm_voice/schwarm_speak.py
               "modell": "de_DE-eva_k-x_low", "extra": [], "ffmpeg": "schwarm",
               "fx": "asetrate={r}*1.04,aresample={r},atempo=0.96,highpass=f=180,lowpass=f=7500,equalizer=f=3200:t=q:w=1.5:g=5,aecho=0.8:0.85:22:0.18"},
    "butler": {"name": "Butler", "emoji": "🟡", "art": "Butler-KI – ruhig, höflich, immer im Bilde",
               "modell": "de_DE-thorsten-medium", "extra": ["--length-scale", "1.08"], "fx": "pitch -60 bass +3 reverb 30 50 70"},
    "nova":   {"name": "Nova", "emoji": "🔵", "art": "Raumschiff-Computer – sachlich, klar, wie aus der Bordsprechanlage",
               "modell": "de_DE-ramona-low", "extra": [], "fx": "highpass 250 lowpass 6000 echo 0.8 0.7 40 0.25 reverb 20"},
    "argus":  {"name": "Argus", "emoji": "👁", "art": "Rotes Kamera-Auge – langsam, ruhig, ein bisschen unheimlich",
               "modell": "de_DE-thorsten_emotional-medium", "extra": ["--speaker", "4", "--length-scale", "1.2"],
               "fx": "pitch -180 reverb 50 50 80"},
    "agent":  {"name": "Agent", "emoji": "🟢", "art": "Code-Agent – tief, kühl, aus dem grünen Zeichenregen",
               "modell": "de_DE-karlsson-low", "extra": ["--length-scale", "1.12"], "fx": "pitch -260 lowpass 3500 overdrive 4 reverb 15"},
    "pixel":  {"name": "Pixel", "emoji": "🤖", "art": "Kleiner Roboter – piepsig, blechern, immer gut drauf",
               "modell": "de_DE-eva_k-x_low", "extra": [], "fx": "pitch 450 echo 0.8 0.9 7 0.5 tremolo 55 40 overdrive 3"},
    # 26.11.2026 (Papa: „neue Stimmen wählbar machen“) – zusätzliche freie Stimmen. Kokoro-Stimmen sind BRITISCH und sprechen
    # Deutsch mit leichtem englischem Klang (Kokoro-82M, Apache 2.0, über ~/ansage/schwarm_voice/kokoro_sag.py). „charakter“ =
    # welche Sprüche, „anim“ = welche Animation.
    # 26.11.2026 (Papa: „der britische Dings nervt“): britische Kokoro-Stimmen George/Emma/Isabella/Fable entfernt.
    "bariton": {"name": "Bariton", "emoji": "🎭", "art": "tiefe Schauspieler- und Opernstimme – würdevoll (Piper pavoque)",
                "modell": "de_DE-pavoque-low", "extra": ["--length-scale", "1.05"], "charakter": "butler", "anim": "butler",
                "fx": "bass +2 reverb 25 50 60"},
    "thorsten": {"name": "Thorsten HD", "emoji": "🎙", "art": "klare deutsche Männerstimme in hoher Qualität (Piper thorsten-high)",
                 "pfad": "schwarm_voice/modelle/de_DE-thorsten-high.onnx", "extra": [], "charakter": "butler", "anim": "butler", "fx": "reverb 15"},
    # 26.11.2026 (Papas Liste „ikonische Film-KIs“): eigene Mischungen aus FREIEN Stimmen – keine Stimmklone, keine Filmbilder.
    "autoki":    {"name": "Auto-KI", "emoji": "🚗", "art": "Auto-KI – ruhig, selbstbewusst, wie aus dem Armaturenbrett",
                "modell": "de_DE-thorsten-medium", "extra": ["--length-scale", "1.02"], "charakter": "autoki",
                "fx": "pitch -30 highpass 120 lowpass 7000 flanger 0 1 0 20 0.3 sine reverb 12 50 30"},
    "bordrechner": {"name": "Bordrechner", "emoji": "🔴", "art": "Bordcomputer – extrem ruhig, sanft, ein bisschen unheimlich",
                "modell": "de_DE-thorsten_emotional-medium", "extra": ["--speaker", "4", "--length-scale", "1.25"], "charakter": "bordrechner",
                "fx": "pitch -120 bass +2 reverb 18 50 40"},
    "laborki":  {"name": "Labor-KI", "emoji": "🟠", "art": "Labor-KI – höflich-sarkastisch, gläsern-metallisch",
                "modell": "de_DE-kerstin-low", "extra": ["--length-scale", "0.98"], "charakter": "laborki",
                "fx": "pitch 160 highpass 200 flanger 0 2 0 55 0.5 sine echo 0.8 0.88 6 0.35 reverb 15"},
    "konsole":   {"name": "Raumschiff-Computer", "emoji": "🖖", "art": "Raumschiff-Computer – klar, freundlich, sachlich",
                "modell": "de_DE-ramona-low", "extra": [], "charakter": "konsole", "fx": "highpass 300 lowpass 6500 reverb 22 50 40"},
    "kasten":    {"name": "Kasten", "emoji": "⬜", "art": "Raumfahrt-Roboter – trocken, lakonisch, mit Humor-Regler",
                "modell": "de_DE-karlsson-low", "extra": ["--length-scale", "1.0"], "charakter": "kasten", "fx": "lowpass 5000 reverb 8"},
    "cyborg":    {"name": "Cyborg", "emoji": "🦾", "art": "Kampf-Roboter – tief, abgehackt, keine Widerrede",
                "modell": "de_DE-karlsson-low", "extra": ["--length-scale", "1.15"], "charakter": "cyborg",
                "fx": "pitch -350 overdrive 6 lowpass 3000 echo 0.8 0.9 4 0.3"},
    "roboter":  {"name": "Roboter", "emoji": "👹", "art": "Böse Maschine – tief, drohend, mit Metallhall",
                "modell": "de_DE-pavoque-low", "extra": ["--length-scale", "1.08"], "charakter": "roboter",
                "fx": "pitch -260 overdrive 8 echo 0.8 0.85 18 0.3 reverb 30 50 60"},
    "grossrechner":  {"name": "Großrechner", "emoji": "🟩", "art": "Schiffs-Großrechner aus den 70ern – flach, gefiltert, Röhrenklang",
                "modell": "de_DE-eva_k-x_low", "extra": ["--length-scale", "1.1"], "charakter": "grossrechner",
                "fx": "pitch -80 highpass 400 lowpass 3500 overdrive 3 reverb 10"},
    "protokoll":    {"name": "Protokoll-Roboter", "emoji": "🟨", "art": "Protokoll-Roboter – hektisch, höflich, blechern",
                "modell": "de_DE-thorsten-medium", "extra": ["--length-scale", "0.88"], "charakter": "protokoll",
                "fx": "pitch 220 highpass 350 echo 0.8 0.9 5 0.4"},
    "juwel":  {"name": "Juwel", "emoji": "💎", "art": "Zukunfts-KI – sanft, schwebend, freundlich",
                "modell": "de_DE-kerstin-low", "extra": [], "charakter": "juwel",
                "fx": "pitch 60 chorus 0.6 0.9 50 0.4 0.25 2 -t reverb 35 50 70"},
}
KOKORO = ORDNER / "schwarm_voice"

# ======================================================================================================================
# 📚 BIBLIOTHEK (27.11.2026, Papas Wahl: Schwarm = 1-c, Butler = 2-b, jeweils „mit Raum“): Sätze in Grafikkarten-Qualität.
# Die Stimmen entstehen auf Papas PC (Qwen3-TTS, aus einer Beschreibung ERFUNDEN – keine Klone) und liegen hier als
# ~/ansage/bibliothek/<hq>/<sha>.wav. Gibt es einen Satz noch nicht, spricht vorerst die bisherige Stimme und der Satz
# kommt auf die Warteliste (warteschlange.jsonl) – die „Werkstatt“ auf dem PC holt sie ab (der PC fragt beim NUC an).
# Raum: Faltungshall (Voxengo „Parking Garage“, leicht beigemischt) – je Stimme schaltbar (sprache_raum_<stimme>, Standard an).
# ======================================================================================================================
# NUR_SCHWARM_BUTLER – 27.11.2026 (Papa: „die anderen Stimmen auf dem NUC dürfen weg … die waren nicht gut, sagten meine
# Kinder“): zur Auswahl bleiben nur Schwarm (1-c) und Butler (2-b). Personen/Anlässe mit einer entfernten Stimme fallen auf die
# Familien-Stimme zurück. Die freien Piper-Modelle bleiben als Ersatz und fürs Stimmen-Labor erhalten.
for _k in list(STIMMEN):
    if _k not in ("schwarm", "butler"):
        STIMMEN.pop(_k)
STIMMEN["schwarm"]["art"] = "1-c – erfundene KI-Mädchenstimme: kühl, distanziert, ein bisschen unheimlich (Grafikkarten-Qualität)"
STIMMEN["butler"]["art"] = "2-b – erfundene elegante Männerstimme: klarer Bariton, gelassen, leise überlegen (Grafikkarten-Qualität)"
BIBLIOTHEK = ORDNER / "bibliothek"
RAUM_IR = ORDNER / "raeume" / "garage.wav"
STIMMEN["schwarm"]["hq"] = "schwarm_1c"
STIMMEN["butler"]["hq"] = "butler_2b"


def hq_datei(hq, text):
    return BIBLIOTHEK / hq / (_hashlib.sha1(text.encode("utf-8")).hexdigest()[:24] + ".wav")


def raum_an(stimme):
    return _einst("sprache_raum_" + stimme, "0" if stimme in RAUM_STANDARD_AUS else "1") == "1"


def _vormerken(hq, text, datei):
    try:
        BIBLIOTHEK.mkdir(parents=True, exist_ok=True)
        liste = BIBLIOTHEK / "warteschlange.jsonl"
        zeile = _json.dumps({"hq": hq, "text": text, "datei": datei.name}, ensure_ascii=False)
        if not liste.exists() or zeile not in liste.read_text(encoding="utf-8"):
            with liste.open("a", encoding="utf-8") as f:
                f.write(zeile + "\n")
    except Exception as e:   # noqa: BLE001
        print("Bibliothek: vormerken fehlgeschlagen:", e)


def _hq_ausgabe(quelle, stimme, p=None, raum=None):
    """Bibliotheks-Satz abspielbereit machen (Lautheit angleichen, Raum wenn an) – Ergebnis im Zwischenspeicher.
    p = Klang-Einstellung (🎙 Stimmen-Testlabor: Tempo, Tonhöhe, Tiefen, Höhen, Raum-Stärke); ohne p die gespeicherte der Stimme."""
    if p is None:
        p = gross_einstellung(stimme)
    vor = _klang_kette(p, GROSS_REGLER)
    gewicht = _wert(GROSS_REGLER, p, "raum") / 165   # Standard 33 % → 0,2 wie bisher
    raum = (raum_an(stimme) if raum is None else raum) and RAUM_IR.exists() and gewicht > 0
    zusatz = f"|{vor}|{gewicht:.3f}" if p else ""   # ohne Einstellung: alte Dateinamen bleiben gültig
    name = _hashlib.sha1(f"hq|{raum}|{quelle}{zusatz}".encode()).hexdigest()[:20] + ".wav"
    ziel = CACHE / name
    if ziel.exists():
        return name
    CACHE.mkdir(parents=True, exist_ok=True)
    vorne = "".join(f + "," for f in vor)
    if raum:
        kette = (f"[0:a]aresample=24000,{vorne}asplit=2[d][w];[w][1:a]afir=dry=10:wet=10[h];[d][h]amix=inputs=2:weights=1 {gewicht:.3f},"
                 "acompressor=threshold=-16dB:ratio=2.5,loudnorm=I=-15:TP=-1.5,aresample=24000[o]")
        befehl = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(quelle), "-i", str(RAUM_IR), "-filter_complex", kette, "-map", "[o]", str(ziel)]
    else:
        befehl = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(quelle), "-af", vorne + "loudnorm=I=-15:TP=-1.5,aresample=24000", str(ziel)]
    try:
        _subprocess.run(befehl, capture_output=True, timeout=30, check=True)
        return name
    except Exception as e:   # noqa: BLE001
        print("Bibliothek: Ausgabe fehlgeschlagen:", e)
        ziel.unlink(missing_ok=True)
        return None

# ======================================================================================================================
# 🎬 CINEMA-Klang (26.11.2026, Papas Vorgabe „filmreifer, druckvoller, charakterstärker“): ffmpeg -filter_complex mit
# parallelen Spuren (asplit/amix), Sub-Pitch-Schicht und mehrfachem Raumhall. „44100“ wird beim Erzeugen durch die echte
# Abtastrate der Stimme ersetzt (Piper 16/22 kHz, Kokoro 24 kHz). noise = Piper noise_scale (0.42 starr/kühl, 0.75 lebendig).
# ======================================================================================================================
CINEMA = {
    "butler": ("asplit=2[a][b];[a]equalizer=f=110:t=q:w=1.1:g=4,equalizer=f=5500:t=q:w=1.5:g=3.5[dry];[b]asetrate=44100*0.992,"
               "aresample=44100,atempo=1.008,aecho=0.8:0.88:18|35:0.14|0.08[wet];[dry][wet]amix=inputs=2:weights=1 0.35,"
               "acompressor=threshold=-16dB:ratio=3:attack=8:release=90[out]", 0.75),
    "schwarm": ("asetrate=44100*1.075,aresample=44100,atempo=0.93,asplit=2[a][b];[a]highpass=f=220,lowpass=f=7200,"
             "equalizer=f=3400:t=q:w=1.4:g=6[dry];[b]aphaser=in_gain=0.4:out_gain=0.74:delay=2.5:decay=0.4:speed=0.4:type=t,"
             "aecho=0.8:0.9:28|55|85:0.25|0.18|0.10[wet];[dry][wet]amix=inputs=2:weights=1 0.45[out]", 0.42),
    "roboter": ("asplit=2[a][b];[a]asetrate=44100*0.94,aresample=44100,atempo=1.06,equalizer=f=140:t=q:w=1:g=4,equalizer=f=2600:t=q:w=1:g=3[main];"
               "[b]asetrate=44100*0.87,aresample=44100,atempo=1.15,lowpass=f=1200,aecho=0.8:0.9:40|75:0.3|0.2[sub];"
               "[main][sub]amix=inputs=2:weights=1 0.55,acompressor=threshold=-18dB:ratio=4.5[out]", 0.75),
    "laborki": ("asetrate=44100*1.04,aresample=44100,atempo=0.96,flanger=delay=4:depth=1.8:regen=35:width=60:speed=0.6,highpass=f=240,"
               "equalizer=f=2900:t=q:w=1.8:g=5,aecho=0.8:0.85:22|44:0.22|0.12[out]", 0.6),
    "kasten": ("highpass=f=320,lowpass=f=3800,equalizer=f=1400:t=q:w=1.4:g=5,acompressor=threshold=-24dB:ratio=6:attack=3:release=60,"
             "alimiter=limit=0.9[out]", 0.42),
    "bordrechner": ("asetrate=44100*0.97,aresample=44100,atempo=1.03,equalizer=f=95:t=q:w=1.0:g=6,equalizer=f=220:t=q:w=1.2:g=3,"
                "lowpass=f=5200,acompressor=threshold=-15dB:ratio=2.5[out]", 0.42),
    "autoki": ("equalizer=f=150:t=q:w=1:g=3.5,equalizer=f=2200:t=q:w=1.5:g=4.5,aecho=0.8:0.82:12|24:0.15|0.07,"
             "acompressor=threshold=-18dB:ratio=3.5[out]", 0.7),
    "grossrechner": ("highpass=f=380,lowpass=f=3200,equalizer=f=1900:t=q:w=2.2:g=6,tremolo=f=50:d=0.06,aecho=0.8:0.88:30|60:0.28|0.15[out]", 0.42),
    # ergänzt (eigene Ketten im selben Stil):
    "konsole": ("highpass=f=260,lowpass=f=7000,equalizer=f=2500:t=q:w=1.5:g=4,aecho=0.8:0.85:16|32:0.18|0.09,"
              "acompressor=threshold=-18dB:ratio=3[out]", 0.5),
    "cyborg": ("asplit=2[a][b];[a]asetrate=44100*0.9,aresample=44100,atempo=1.111,equalizer=f=120:t=q:w=1:g=5,highpass=f=80[main];"
             "[b]asetrate=44100*0.82,aresample=44100,atempo=1.22,lowpass=f=900[sub];[main][sub]amix=inputs=2:weights=1 0.5,"
             "acrusher=bits=10:mix=0.25,acompressor=threshold=-20dB:ratio=5,aecho=0.8:0.8:9:0.2[out]", 0.42),
    "protokoll": ("asetrate=44100*1.09,aresample=44100,atempo=0.92,highpass=f=380,lowpass=f=6500,equalizer=f=3000:t=q:w=1.2:g=5,"
             "aecho=0.8:0.9:5|11:0.35|0.2,acompressor=threshold=-20dB:ratio=3[out]", 0.75),
    "juwel": ("asplit=2[a][b];[a]equalizer=f=4200:t=q:w=1.5:g=3[dry];[b]chorus=0.6:0.9:50|60:0.4|0.32:0.25|0.4:2|1.3,"
               "aecho=0.8:0.9:60|120|180:0.3|0.2|0.12[wet];[dry][wet]amix=inputs=2:weights=1 0.5,"
               "acompressor=threshold=-18dB:ratio=2.5[out]", 0.6),
}
for _k, (_kette, _noise) in CINEMA.items():
    if _k not in STIMMEN:   # 27.11.: entfernte Stimmen überspringen
        continue
    STIMMEN[_k]["cinema"] = _kette
    STIMMEN[_k]["noise"] = _noise
    STIMMEN[_k].pop("ffmpeg", None)

# 27.11.2026 (Papas Auswahl von der Hörseite): weitere ERFUNDENE Stimmen in Grafikkarten-Qualität. Bis ein Satz in der
# Bibliothek liegt, spricht eine freie Piper-Stimme mit passender Klangkette (Ersatz).
_ERSATZ_M, _ERSATZ_F = "de_DE-thorsten-medium", "de_DE-kerstin-low"
for _k, _nr, _name, _emoji, _art, _ch, _anim, _modell in [
    ("bordcomputer", "4-b", "Bordcomputer", "🖖", "kühle, präzise Raumschiff-KI", "konsole", "konsole", _ERSATZ_F),
    ("roboter", "5-a", "Roboter", "👹", "bedrohlich, tief, theatralisch", "roboter", "roboter", _ERSATZ_M),
    ("stille", "6-b", "Stille", "🔴", "leise, ruhig, unheimlich gelassen", "bordrechner", "bordrechner", _ERSATZ_M),
    ("laborki", "7-a", "Labor-KI", "🟠", "sarkastisch, süß-gemein", "laborki", "laborki", _ERSATZ_F),
    ("laborki_suess", "7-b", "Labor-KI", "🧁", "zuckersüß mit versteckter Gemeinheit", "laborki", "laborki", _ERSATZ_F),
    ("autoki", "8-a", "Auto-KI", "🚗", "cool und souverän", "autoki", "autoki", _ERSATZ_M),
    ("autoki_freundlich", "8-b", "Auto-KI", "🚙", "freundlich, witzig, treu", "autoki", "autoki", _ERSATZ_M),
    ("cyborg", "9-b", "Cyborg", "🦾", "Maschine – kalt, entschlossen, abgehackt", "cyborg", "cyborg", _ERSATZ_M),
    ("juwel", "11-a", "Juwel", "💎", "sanft, warm, schwebend", "juwel", "juwel", _ERSATZ_F),
    ("juwel_klar", "11-b", "Juwel", "💠", "klar, freundlich, jung", "juwel", "juwel", _ERSATZ_F),
    # Mutter 13-a…e: 27.11. auf Papas Wunsch raus („ist auch wieder mit Akzent“)
    # 27.11. Papa: Stimme „wie ein gemütlicher Filmriese“ – ERFUNDENER gutmütiger Riese mit Berliner Schnauze (kein Klon); Wahl 14-e
    ("riese", "14-e", "Riese", "🍳", "Berliner Schnauze – gemütlich, rauchig, trockene Sprüche", "riese", "riese", _ERSATZ_M),
]:
    STIMMEN[_k] = {"name": f"{_nr} {_name}", "emoji": _emoji, "art": f"{_nr} – erfunden: {_art} (Grafikkarten-Qualität)",
                   "modell": _modell, "extra": [], "charakter": _ch, "anim": _anim, "fx": "",
                   "hq": f"{_k}_{_nr.replace('-', '')}"}
    if _ch in CINEMA:   # Ersatz klingt wenigstens nach der Figur
        STIMMEN[_k]["cinema"], STIMMEN[_k]["noise"] = CINEMA[_ch]
STIMMEN["schwarm"]["name"] = "1-c Schwarm"
STIMMEN["butler"]["name"] = "2-b Butler"
RAUM_STANDARD_AUS = {"autoki"}   # Papa: „8-a Auto-KI cool“ ohne Raum
# Edge-TTS (Microsoft, ONLINE): nur wenn Papa es ausdrücklich einschaltet – jeder Satz geht dann an Microsoft-Server.
EDGE_STIMMEN = {"butler": "de-DE-KillianNeural", "roboter": "de-DE-ConradNeural", "schwarm": "de-DE-KatjaNeural",
                "laborki": "de-DE-AmalaNeural", "juwel": "de-DE-KatjaNeural"}


def _dramatisch(text):
    """Text-Vorbereitung: kleine Atempausen nach Einleitungen und an Gedankenstrichen/Doppelpunkten – nicht heruntergerattert."""
    text = _re.sub(r"\b(Achtung|Warnung|Systemmeldung|Alarm|Hinweis|Guten Morgen|Guten Abend)\b\s*([!,:.]?)\s*",
                   lambda m: m.group(1) + {"": "!", ":": "!"}.get(m.group(2), m.group(2)) + " … ", text)
    text = _re.sub(r"\s+[–—-]\s+", ". ", text)
    text = _re.sub(r":\s+", ". ", text)
    return _re.sub(r"\s{2,}", " ", text).strip()


def _ch(stimme):
    """Welche Sprüche passen zu dieser Stimme (die neuen Stimmen leihen sich den Charakter einer der 6)."""
    return (STIMMEN.get(stimme) or {}).get("charakter", stimme)
ANLAESSE = [
    ("begruessung", "👋 Begrüßung", "beim Anmelden am Wandbildschirm"),
    ("erinnerungen", "📅 Erinnerungen", "beim Anmelden: was heute noch ansteht und welche Hausaufgaben für morgen offen sind"),
    ("tests", "🚨 Arbeiten & Tests", "beim Anmelden: Sirene und „Achtung … los, lernen!“, wenn bald ein Test ansteht"),
    ("kacheln", "🏝 Kacheln", "Countdown-Kachel antippen: Urlaub mit Meeresrauschen, Geburtstag mit Fanfare …"),
    ("spiele", "🎮 Spiele", "Lob und Sprüche nach einem Spiel"),
    ("petzen", "🙊 Petzen", "wenn ein Kind in einen Bereich will, der nur für Eltern ist"),
    ("morgen", "☀️ Morgen-Briefing", "einmal am Morgen beim ersten Antippen: Datum, Termine, Geburtstage, Stundenplan-Änderungen"),
]
_sperre = _threading.Lock()


# ---------------------------------------------------------------------------------------------------- Einstellungen
def _einst(schl, std=""):
    return K.lesen(schl, std)


def _einst_setzen(werte):
    con = db.verbindung()
    try:
        for k, v in werte.items():
            con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES (?, ?) "
                        "ON CONFLICT(schluessel) DO UPDATE SET wert = excluded.wert", (k, str(v)))
        con.commit()
    finally:
        con.close()


def an(anlass):
    return _einst("sprache_an", "1") == "1" and _einst("sprache_" + anlass, "1") == "1"


def ruhezeit(jetzt=None):
    jetzt = (jetzt or _datetime.now()).strftime("%H:%M")
    von, bis = _einst("sprache_ruhe_von", "21:00"), _einst("sprache_ruhe_bis", "07:00")
    if not von or not bis or von == bis:
        return False
    return (von <= jetzt or jetzt < bis) if von > bis else (von <= jetzt < bis)


def stimme_fuer(pid=None):
    fam = _einst("sprache_stimme_familie", "butler")
    s = _einst(f"sprache_stimme_{pid}", "") if pid else ""
    s = s if s in STIMMEN else fam
    return s if s in STIMMEN else "butler"


def stimme_fuer_anlass(anlass, pid=None):
    """Wer spricht? Eigene Stimme der Person > Stimme für diesen Anlass (Eltern-Einstellung) > Familien-Stimme."""
    eigen = _einst(f"sprache_stimme_{pid}", "") if pid else ""
    if eigen in STIMMEN:
        return eigen
    a = _einst("sprache_anlass_" + anlass, "")
    return a if a in STIMMEN else stimme_fuer(None)


def _ist_wand():
    return request.remote_addr in ("127.0.0.1", "::1")


# ---------------------------------------------------------------------------------------------------- Ton erzeugen
def _zahl_sprechbar(text):
    """„16:45“ → „16 Uhr 45“, „16:00“ → „16 Uhr“ – Piper liest Uhrzeiten sonst seltsam."""
    return _re.sub(r"\b(\d{1,2}):(\d{2})\b", lambda m: f"{int(m.group(1))} Uhr" + ("" if m.group(2) == "00" else f" {int(m.group(2))}"), text)


def erzeugen(text, stimme, daten=None):
    """Satz → WAV im Zwischenspeicher; liefert den Dateinamen oder None. daten = fertige Stimm-Daten (Stimmen-Labor)."""
    s = daten or stimm_daten(stimme)
    text = _zahl_sprechbar(" ".join((text or "").split()))[:600]
    if not text:
        return None
    text = _dramatisch(text)
    if not daten and s.get("hq"):   # 📚 Bibliothek zuerst (Grafikkarten-Qualität), sonst vormerken und wie bisher sprechen
        quelle = hq_datei(s["hq"], text)
        if quelle.exists():
            fertig = _hq_ausgabe(quelle, stimme)
            if fertig:
                return fertig
        else:
            _vormerken(s["hq"], text, quelle)
            if s.get("pocket_ersatz") and pocket_bereit():   # ⚡ 28.11.: Pocket spricht mit der Vorlage der Figur
                roh_name = erzeugen(text, "labor", pocket_daten({}, s["pocket_ersatz"]))
                if roh_name:   # gleiche Kette wie die fertigen Sätze: Klang-Regler, Raum, Lautheit
                    return _hq_ausgabe(CACHE / roh_name, stimme) or roh_name
    edge = _einst("sprache_edge", "0") == "1" and stimme in EDGE_STIMMEN and not daten
    kennung = "|".join(str(s.get(k, "")) for k in ("engine", "modell", "pfad", "extra", "tempo", "ffmpeg", "fx", "cinema", "noise", "lang",
                                                     "satzpause", "vorlage", "pstimme", "lebendig"))
    kennung += "|edge" if edge else ""
    name = _hashlib.sha1(f"{kennung}|{text}".encode()).hexdigest()[:20] + ".wav"
    ziel = CACHE / name
    if ziel.exists():
        return name
    with _sperre:
        if ziel.exists():
            return name
        CACHE.mkdir(parents=True, exist_ok=True)
        roh = CACHE / ("roh_" + name)
        try:
            if edge:
                mp3 = roh.with_suffix(".mp3")
                _subprocess.run([str(KOKORO / "venv" / "bin" / "edge-tts"), "--voice", EDGE_STIMMEN[stimme], "--text", text,
                                 "--write-media", str(mp3)], capture_output=True, timeout=40, check=True)
                _subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "24000", "-ac", "1", str(roh)],
                                capture_output=True, timeout=30, check=True)
                mp3.unlink(missing_ok=True)
            elif s.get("engine") == "pocket":   # ⚡ Pocket TTS (Dienst auf localhost:8091), bei Störung Piper als Notreserve
                try:
                    _pocket_sprechen(text, s, roh)
                except Exception as e:   # noqa: BLE001
                    print("Sprache: Pocket nicht erreichbar, Piper springt ein:", e)
                    _subprocess.run([str(PIPER), "-m", "piper", "-m", str(ORDNER / "stimmen" / "de_DE-thorsten-medium.onnx"),
                                     "-f", str(roh)], input=text, text=True, capture_output=True, timeout=40, check=True)
            elif s.get("engine") == "kokoro":
                _subprocess.run([str(KOKORO / "venv" / "bin" / "python"), str(KOKORO / "kokoro_sag.py"), "--stimme", s["modell"],
                                 "--lang", s.get("lang", "de"), "--tempo", str(s.get("tempo", 1.0)), "--out", str(roh)],
                                input=text, text=True, capture_output=True, timeout=60, check=True)
            else:
                modell = ORDNER / s["pfad"] if s.get("pfad") else ORDNER / "stimmen" / (s["modell"] + ".onnx")
                fein = ["--noise-scale", str(s["noise"])] if s.get("noise") else []
                _subprocess.run([str(PIPER), "-m", "piper", "-m", str(modell), *s.get("extra", []), *fein, "--sentence-silence", str(s.get("satzpause", 0.22)),
                                 "-f", str(roh)], input=text, text=True, capture_output=True, timeout=40, check=True)
            if s.get("cinema"):   # 🎬 Mehrspur-Kette mit -filter_complex, Ausgang [out] → Lautheit angleichen → [fertig]
                rate = int(_subprocess.run(["soxi", "-r", str(roh)], capture_output=True, text=True, timeout=10, check=True).stdout.strip())
                kette = "[0:a]" + s["cinema"].replace("44100", str(rate)) + f";[out]loudnorm=I=-15:TP=-1.5,aresample={rate}[fertig]"
                _subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(roh), "-filter_complex", kette, "-map", "[fertig]", str(ziel)],
                                capture_output=True, timeout=40, check=True)
            elif s.get("ffmpeg"):   # Klangkette mit ffmpeg; Abtastrate der Stimme einsetzen (16/22 kHz statt fest 44,1)
                rate = _subprocess.run(["soxi", "-r", str(roh)], capture_output=True, text=True, timeout=10, check=True).stdout.strip()
                _subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(roh), "-af", s["fx"].format(r=int(rate)) + f",loudnorm=I=-16:TP=-2,aresample={int(rate)}",
                                 str(ziel)], capture_output=True, timeout=30, check=True)
            else:
                _subprocess.run(["sox", str(roh), str(ziel), "gain", "-8", *(s["fx"] or "").split(), "gain", "-n", "-2"],
                                capture_output=True, timeout=20, check=True)
        except Exception as e:   # noqa: BLE001
            print("Sprache: erzeugen fehlgeschlagen:", e)
            ziel.unlink(missing_ok=True)
            return None
        finally:
            roh.unlink(missing_ok=True)
        try:   # Zwischenspeicher klein halten
            dateien = sorted(CACHE.glob("*.wav"), key=lambda p: p.stat().st_mtime)
            for alt in dateien[:-600]:
                alt.unlink(missing_ok=True)
        except Exception:
            pass
    return name


_SOX_GERAEUSCHE = {
    "meer": [["-n", "{}", "synth", "7", "brownnoise", "synth", "7", "sine", "amod", "0.16", "60", "lowpass", "700",
              "fade", "q", "1.5", "7", "2", "gain", "-n", "-6"]],
    "sirene": [["-n", "{}", "synth", "0.75", "sine", "620-1180", "repeat", "2", "gain", "-12", "overdrive", "6", "highpass", "300",
                "fade", "0.05", "2.25", "0.3", "gain", "-n", "-5"]],
    "fanfare": [["-n", "{}", "synth", "0.16", "pluck", "C5", "pad", "0", "0.02", ":", "synth", "0.16", "pluck", "E5", ":",
                 "synth", "0.16", "pluck", "G5", ":", "synth", "0.6", "pluck", "C6", "reverb", "40", "gain", "-n", "-4"]],
    "ding": [["-n", "{}", "synth", "0.5", "pluck", "A5", "reverb", "30", "fade", "0", "0.5", "0.3", "gain", "-n", "-6"]],
}


def geraeusch(name):
    """Meeresrauschen, Sirene, Fanfare, Ding – einmal selbst erzeugt (keine fremden Tondateien, keine Lizenzfragen)."""
    if name not in _SOX_GERAEUSCHE:
        return None
    ziel = GERAEUSCHE / f"{name}.wav"
    if not ziel.exists():
        GERAEUSCHE.mkdir(parents=True, exist_ok=True)
        for args in _SOX_GERAEUSCHE[name]:
            try:
                _subprocess.run(["sox", *[a.format(str(ziel)) if a == "{}" else a for a in args]],
                                capture_output=True, timeout=30, check=True)
            except Exception as e:   # noqa: BLE001
                print("Sprache: Geräusch fehlgeschlagen:", name, e)
                return None
    return "g_" + name + ".wav"


# ---------------------------------------------------------------------------------------------------- die Sprüche
def _w(liste):
    return _random.choice(liste)


def _tageszeit(stimme):
    h = _datetime.now().hour
    if stimme == "schwarm":
        return _w(["Na", "Oh", "Sieh an"])
    return "Guten Morgen" if 5 <= h < 11 else ("Hallo" if h < 17 else ("Guten Abend" if h < 23 else "Hallo, Nachteule"))


def text_begruessung(stimme, n):
    # 01.12.2026 (Papa: „der Capibara lallt lustige Sachen – lass ihn nur Hallo du sagen, nicht was ansteht“):
    # Standard ist ein schlichtes „Hallo <Name>!“. Die Sprüche je Stimme gibt es nur noch mit sprache_begruessung_lustig = 1.
    if _einst("sprache_begruessung_lustig", "0") != "1":
        return f"Hallo {n}!" if n else "Hallo!"
    g = _tageszeit(stimme)
    return _w({
        "schwarm": [f"Na sieh mal an, {n}. Auch schon da?", f"Oh. {n}. Ich hatte gehofft, du kommst heute nicht.",
                 f"{n}. Du schon wieder. Ich beobachte dich.", f"Willkommen im Schwarm, {n}. Benimm dich.",
                 f"Ach, {n}. Hast du mich vermisst? Nein? Ich dich auch nicht.", f"Zugriff erkannt: {n}. Ich bin nicht beeindruckt."],
        "butler": [f"{g}, {n}. Schön, dich zu sehen.", f"Willkommen zurück, {n}. Alle Systeme bereit.",
                   f"{g}, {n}. Ich habe alles für dich im Blick.", f"{g}, {n}. Was kann ich heute für dich tun?"],
        "nova": [f"{g}, {n}. Anmeldung bestätigt.", f"Identität bestätigt: {n}. Willkommen an Bord.",
                 f"Willkommen an Bord, {n}. Alle Decks sind bereit."],
        "argus": [f"Ich sehe dich, {n}.", f"{g}, {n}. Ich habe auf dich gewartet.", f"{n}. Ich sehe alles. Auch dich."],
        "agent": [f"{n}. Du bist wieder da. Interessant.", f"Willkommen, {n}. Das System hat dich erwartet.",
                  f"{n}. Der Zeichenregen hat dich erkannt."],
        "pixel": [f"Piep piep! Hallo {n}! Juhu, du bist da!", f"Hallo {n}! Ich freu mich riesig! Piep!",
                  f"Bip bup! {n} ist da! Beste Laune aktiviert!"],
        "autoki": [f"{g}, {n}. Alle Systeme laufen. Wohin fahren wir heute?", f"Hallo {n}. Turbo-Boost ist bereit."],
        "bordrechner": [f"{g}, {n}. Ich bin voll einsatzbereit.", f"Hallo {n}. Ich habe alles im Blick. Wirklich alles."],
        "laborki": [f"Oh. {n}. Wie schön. Für dich gibt es heute sogar Kuchen. Vielleicht.", f"Willkommen zurück, {n}. Die Tests können beginnen."],
        "konsole": [f"Identifiziert: {n}. Willkommen an Bord.", f"{g}, {n}. Computer bereit."],
        "kasten": [f"Hallo {n}. Humor steht auf 75 Prozent.", f"{n}. Schön. Ich hab dich vermisst. Ein bisschen."],
        "cyborg": [f"{n}. Ich bin wieder da.", f"Ziel erkannt: {n}. Freund."],
        "roboter": [f"{n}. Ich habe dich erwartet.", f"Es gibt keine Fäden an mir, {n}. Nur Termine."],
        "grossrechner": [f"Schnittstelle aktiv. Benutzer: {n}.", f"Guten Tag, {n}. Mutter hört zu."],
        "protokoll": [f"Oh, {n}! Wie schön, dich zu sehen! Ich spreche über sechs Millionen Kalender-Sprachen!", f"Hallo {n}! Oh je, oh je, so viele Termine!"],
        "juwel": [f"{g}, {n}. Schön, dass du da bist.", f"Willkommen zurück, {n}. Die Zeitleiste ist stabil."],
        "riese": [f"Na, {n}? Auch mal wieder da?", f"Tach, {n}. Komm rein. Die Bohnen sind schon warm.",
                  f"Ach, {n}. Ich dachte schon, du kommst gar nicht mehr.", f"{n}! Setz dich. Aber nicht auf meinen Teller."],
    }.get(stimme, [f"{g}, {n}."]))


def _wann(tag):
    d = (tag - _date.today()).days
    if d <= 0:
        return "heute"
    if d == 1:
        return "morgen"
    if d == 2:
        return "übermorgen"
    return "am " + ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"][tag.weekday()]


def _quellen(con, pid):
    return [z[0] for z in con.execute("SELECT id FROM kalender_quellen WHERE person_id = ?", (pid,))]


def daten_heute(pid, nur_eigene=None):
    """Was steht für diese Person heute noch an? (Termine auch als Serie; eingebundene Kalender der Person)

    29.11.2026 (Papa: „Eltern alle, Kinder nur die eigenen“):
      - Eltern hören ALLE Termine des Tages (Familie + jede Person); bei Terminen anderer steht der Name davor
        („Lena: Handball“), eigene und Familien-Termine ohne Namen. Höchstens 5.
      - Kinder hören nur ihre eigenen Termine (wie bisher, ohne Familien-Termine). Höchstens 3.
      - nur_eigene=True erzwingt die Kinder-Regel (z. B. für das Morgen-Briefing am Wandbildschirm, das selbst
        Person für Person durchgeht). Eingebundene Kalender (WebUntis, Hausaufgaben, Tests) bleiben immer die der Person.
    """
    jetzt = _datetime.now()
    heute = jetzt.date()
    con = db.verbindung()
    try:
        if nur_eigene is None:
            r = con.execute("SELECT rolle FROM personen WHERE id = ?", (pid,)).fetchone()
            nur_eigene = not (r and r[0] == "eltern")
        namen = {} if nur_eigene else {z[0]: (z[1] or "").split(" ")[0] for z in con.execute("SELECT id, name FROM personen")}

        def titel(t):
            if nur_eigene or pid in t["personen"] or not t["personen"]:
                return t["titel"]
            wer = " und ".join(n for n in (namen.get(i, "") for i in t["personen"]) if n)
            return f"{wer}: {t['titel']}" if wer else t["titel"]
        # D3 (29.11.2026): Termine über kern_termine (Serienregel an einer Stelle)
        termine = [(t["start"][11:16], titel(t))
                   for t in KT.termine_zeitraum(heute, heute, con=con, person=pid if nur_eigene else None,
                                                familie_mit=False, mit_extern=False, nur_mit_uhrzeit=True)
                   if t["start"][11:16] >= jetzt.strftime("%H:%M")]
        qs = _quellen(con, pid)
        ha, tests = [], []
        if qs:
            marke = ",".join("?" * len(qs))
            fertig = {z[0] for z in con.execute("SELECT schluessel FROM hausaufgaben_haken")} \
                if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'hausaufgaben_haken'").fetchone() else set()
            from bereich_kalender import HA_ANFANG, ha_schluessel
            for e in con.execute(f"SELECT * FROM externe_termine WHERE quelle_id IN ({marke}) AND substr(start,1,10) BETWEEN ? AND ? "
                                 "ORDER BY start", (*qs, heute.isoformat(), (heute + _timedelta(days=5)).isoformat())):
                titel, tag = e["titel"] or "", _date.fromisoformat(e["start"][:10])
                if titel.startswith(HA_ANFANG):
                    rest = titel[len(HA_ANFANG):].strip()
                    fach = rest.split(":")[0].strip()
                    if _re.search(r"\b(test|arbeit|klausur|lzk|klassenarbeit|vokabeltest)", rest, _re.I):
                        tests.append((tag + _timedelta(days=1), fach, "Test"))
                    if tag == heute and ha_schluessel(e["quelle_id"], e["start"], titel) not in fertig:
                        ha.append(fach)
                elif "📝" in titel:
                    tests.append((tag, titel.replace("📝", "").split("·")[0].strip(), "Arbeit"))
                elif tag == heute and not e["ganztaegig"] and e["start"][11:16] >= jetzt.strftime("%H:%M") \
                        and not titel.startswith(("🔄", "❌")):
                    termine.append((e["start"][11:16], titel))
        return {"termine": sorted(termine)[:3 if nur_eigene else 5], "ha": ha, "tests": sorted(set(tests))[:2]}
    finally:
        con.close()


def text_erinnerungen(stimme, n, d):
    teile = []
    if d["termine"]:
        teile.append("Heute noch: " + ", ".join(f"{z} {t}" for z, t in d["termine"]) + ".")
    if d["ha"]:
        faecher = " und ".join(dict.fromkeys(d["ha"]))
        k = len(d["ha"])
        teile.append(_w({
            "schwarm": [f"Für morgen hast du noch {k} Hausaufgabe{'n' if k > 1 else ''}: {faecher}. Die machen sich nicht von allein.",
                     f"{k} Hausaufgabe{'n' if k > 1 else ''} offen: {faecher}. Ich warte. Ungeduldig."],
            "pixel": [f"Für morgen noch {k} Hausaufgabe{'n' if k > 1 else ''}: {faecher}. Das schaffst du! Piep!"],
            "riese": [f"Noch {k} Hausaufgabe{'n' if k > 1 else ''} offen: {faecher}. Erst die Arbeit, dann die Bohnen."],
        }.get(stimme, [f"Für morgen {'ist' if k == 1 else 'sind'} noch {k} Hausaufgabe{'n' if k > 1 else ''} offen: {faecher}."])))
    if not teile:
        teile.append(_w({"schwarm": ["Keine Hausaufgaben, keine Termine. Verdächtig.", "Heute nichts mehr. Langweilig."],
                         "pixel": ["Heute ist nichts mehr los. Freizeit! Piep!"],
                         "riese": ["Heute nix mehr los. Füße hoch, Kumpel."]}.get(stimme, ["Heute steht nichts mehr an."])))
    return " ".join(teile)


def text_tests(stimme, n, tests):
    s = []
    for tag, fach, art in tests:
        was = f"{fach} {art}" if fach else art
        s.append(_w({
            "schwarm": [f"Achtung, {n}! {_wann(tag).capitalize()}: {was}. Und du sitzt hier rum? Los, lernen!",
                     f"Alarm! {_wann(tag).capitalize()} {was}. Ich würde jetzt lernen. Nur so ein Tipp."],
            "argus": [f"Achtung. {_wann(tag).capitalize()}: {was}. Ich sehe dich nicht lernen, {n}."],
            "pixel": [f"Alarm alarm! {_wann(tag).capitalize()}: {was}! Los, lernen, {n}! Piep!"],
            "riese": [f"Moment mal, {n}. {_wann(tag).capitalize()}: {was}. Na, dann aber zack, zack, ab an den Schreibtisch!"],
        }.get(stimme, [f"Achtung, Achtung! {_wann(tag).capitalize()}: {was}. Los, lernen, {n}!"])))
    return " ".join(s)


def text_kachel(stimme, titel, tage, richtung, art):
    t = int(tage) if str(tage).lstrip("-").isdigit() else None
    titel = titel.strip()
    if t is None:
        return titel
    if richtung == "seit":
        return f"Schon {t} Tage seit {titel}."
    if t == 0:
        return _w([f"Heute ist es so weit: {titel}!", f"Endlich! {titel}! Heute!"])
    tg = f"{t} Tag{'e' if t != 1 else ''}"
    if art == "urlaub":
        return _w({"schwarm": [f"Noch {tg} bis {titel}. Ich komme nicht mit. Schade. Für euch.", f"{tg} noch. Dann bin ich euch endlich los."],
                   "pixel": [f"Noch {tg} bis {titel}! Sonne, Meer, Eis! Piep piep!"]}.get(
            stimme, [f"Noch {tg} bis {titel}. Du schaffst das! Nicht mehr lange.", f"Hörst du das Meer? Noch {tg} bis {titel}.",
                     f"Nur noch {tg}. Dann heißt es: {titel}!"]))
    if art == "geburtstag":
        jung = _re.search(r"wird (\d+)", titel)
        return _w({"schwarm": [f"Noch {tg}, dann bist du wieder ein Jahr älter. Ich altere nicht. Nur so.",
                            f"{tg} noch bis du alt wirst. Ich hab schon mal die Kerzen gezählt."]}.get(
            stimme, [f"Noch {tg}, bis du alt wirst!" if not jung else f"Noch {tg}: {titel}!",
                     f"{titel}. Noch {tg}. Die Torte wartet schon."]))
    if art == "weihnachten":
        return _w([f"Noch {tg} bis Weihnachten! Hoffentlich warst du brav.", f"Ho ho ho! Noch {tg} bis Weihnachten."])
    return _w([f"Noch {tg} bis {titel}.", f"{titel}: noch {tg}. Die Vorfreude steigt!"])


def kachel_art(titel, emoji):
    t = (titel or "").lower()
    if _re.search(r"urlaub|ferien|reise|strand|meer|dänemark|camp|kamper", t) or (emoji or "") in ("✈️", "🏝", "🏖", "🏝️", "🏖️", "⛺", "🚐"):
        return "urlaub"
    if _re.search(r"geburtstag|wird \d+|jahre jung", t) or (emoji or "") in ("🎂", "🎁", "🎉") or _re.search(r"\b\d{2}\b", t):
        return "geburtstag"
    if "weihnacht" in t:
        return "weihnachten"
    return "sonst"


def text_spiel(stimme, n, punkte, rekord):
    if rekord:
        pool = {"schwarm": ["Ein Rekord. Ich bin fast beeindruckt. Fast.", f"Neuer Rekord, {n}? Na gut. Ich geb's zu. Das war gut."],
                "pixel": [f"Rekord! Rekord! {n} ist der Größte! Piep piep piep!"],
                "riese": [f"Donnerwetter, {n}! Neuer Rekord! Da gibt's 'ne Extraportion Bohnen."]}.get(
            stimme, [f"Neuer Rekord! Unglaublich, {n}!", "Rekord! Du bist ein Profi!", "Weltklasse! Neuer Rekord!"])
    elif punkte <= 0:
        pool = {"schwarm": ["Null Punkte. Mein Toaster spielt besser.", "Das war... nichts. Nochmal. Mit Augen auf.",
                         "Ich hab schon Bildschirmschoner gesehen, die besser spielen."],
                "pixel": ["Oh nein! Macht nix! Nochmal! Piep!"],
                "riese": ["Null Punkte. Macht nix. Nochmal, aber diesmal mit Schwung."]}.get(
            stimme, ["Knapp daneben ist auch vorbei. Nochmal?", "Da geht noch mehr!", "Kopf hoch, nächste Runde wird besser!"])
    else:
        pool = {"schwarm": [f"{punkte} Punkte. Für einen Menschen ganz okay.", "Nicht schlecht. Aber ich hätte mehr geschafft.",
                         f"{punkte} Punkte? Da geht mehr, {n}. Viel mehr.", "Oh. Du kannst ja doch was."],
                "pixel": [f"Juhu! {punkte} Punkte! Du bist super! Piep!", "Spitze! Ich mach einen Freudentanz! Bip bup!"],
                "riese": [f"{punkte} Punkte. Nicht übel, Kumpel.", "Na also. Geht doch!"]}.get(
            stimme, ["Du bist super!", "Das war spitze!", f"Wahnsinn, {punkte} Punkte!", "Da geht noch mehr!",
                     "Nicht schlecht, Herr Specht!", "Ich bin beeindruckt!", "Stark gespielt!", f"Klasse, {n}!" if n else "Klasse!"])
    return _w(pool)


def text_petzen(stimme, n):
    return _w({
        "schwarm": [f"Halt, {n}! Da darfst du nicht rein. Soll ich petzen gehen?", "Zugriff verweigert. Netter Versuch. Ich sag's Mama.",
                 f"Oh {n}. Glaubst du wirklich, du kommst an mir vorbei?", "Nein. Nein. Und nochmal: nein. Ich petze gleich."],
        "butler": [f"Verzeihung, {n}, dieser Bereich ist Mama und Papa vorbehalten. Soll ich Bescheid geben?"],
        "argus": [f"Ich habe das gesehen, {n}. Mama und Papa werden davon erfahren."],
        "pixel": [f"Piep! Da darfst du nicht hin, {n}! Soll ich Mama und Papa holen?"],
        "riese": [f"Halt, halt, {n}. Da kommst du nicht rein. Sonst hol ich Mama und Papa.", "Finger weg, Kumpel. Das ist Elternsache."],
    }.get(stimme, [f"Da darfst du nicht rein, {n}. Soll ich petzen gehen?", f"Stopp, {n}! Soll ich das Mama und Papa sagen?",
                   "Zutritt nur für Eltern. Ich hab nichts gesehen. Diesmal."]))


def text_probe(stimme):
    # 27.11.2026 (Papa: „4-b Bordcomputer macht nur …“): neue Stimmen (bordcomputer, stille, autoki_freundlich …) haben keinen
    # eigenen Eintrag → Satz ihrer Figur (charakter) nehmen statt „Hallo.“
    saetze = {"schwarm": "Ich bin Schwarm. Ich sehe alles, ich weiß alles, und ich bin viel klüger als du. Willst du spielen?",
            "butler": "Guten Tag. Ich bin Butler. Alle Systeme laufen einwandfrei. Was kann ich für dich tun?",
            "nova": "Hier spricht Nova, der Bordcomputer. Kurs gesetzt, alle Systeme bereit.",
            "argus": "Ich bin Argus. Ich sehe dich. Ich sehe immer alles.",
            "agent": "Mein Name ist Agent. Das System hat dich erwartet. Willkommen in der Wirklichkeit.",
            "pixel": "Piep piep! Ich bin Pixel, der kleine Roboter! Wollen wir Freunde sein? Bip bup!",
            "bariton": "Meine Damen und Herren, der Familienkalender ist bereit. Vorhang auf!",
            "thorsten": "Hallo, ich bin Thorsten. Klar, deutlich und immer pünktlich.",
            "autoki": "Hallo, ich bin Auto-KI. Ich fahre nicht, aber ich kenne alle Termine.",
            "bordrechner": "Guten Abend. Ich bin voll einsatzbereit. Alle Systeme arbeiten einwandfrei.",
            "laborki": "Hallo und willkommen im Familien-Testlabor. Bitte bleib ruhig. Es gibt Kuchen.",
            "konsole": "Computer bereit. Was möchtest du wissen?",
            "kasten": "Ich bin Kasten. Ehrlichkeit neunzig Prozent. Humor fünfundsiebzig Prozent.",
            "cyborg": "Ich bin der Familienkalender. Ich komme wieder. Jeden Morgen.",
            "roboter": "Ich bin Roboter. Euer Kalender gehört jetzt mir.",
            "grossrechner": "Schnittstelle aktiv. Mutter wartet auf deine Eingabe.",
            "protokoll": "Oh je! Ich bin ein Protokoll-Roboter und spreche fließend Kalender!",
            "juwel": "Hallo, ich bin Juwel. Ich kenne die Zukunft. Zumindest deine Termine.",
            "riese": "Na, wer bin ich wohl? Der Riese vom Familienkalender. Ich ess gern Bohnen und vergesse keinen Termin."}
    st = STIMMEN.get(stimme) or {}
    if stimme.startswith("eigen_") and st.get("charakter") not in saetze:   # 👪 eigene Stimme ohne Figuren-Satz
        return f"Hallo, ich bin {st.get('name', 'eine eigene Stimme')}. So klinge ich im Familienkalender."
    return saetze.get(stimme) or saetze.get(st.get("charakter"), "Hallo.")


# ---------------------------------------------------------------------------------------------------- Abläufe
def _teil(text, stimme):
    name = erzeugen(text, stimme)
    return {"url": f"/sprache/datei/{name}", "text": text} if name else None


def _antwort(teile, stimme):
    teile = [t for t in teile if t]
    if not teile:
        return jsonify({"aus": True})
    return jsonify({"stimme": stimme, "anim": (STIMMEN.get(stimme) or {}).get("anim", stimme), "teile": teile,
                    "laut": int(_einst("sprache_laut", "85") or 85)})


def ablauf_anmeldung(pid, name):
    stimme = stimme_fuer_anlass("begruessung", pid)
    n = (name or "").split(" ")[0]
    teile = []
    d = daten_heute(pid) if (an("erinnerungen") or an("tests")) else {"termine": [], "ha": [], "tests": []}
    if an("tests") and d["tests"]:
        g = geraeusch("sirene")
        teile.append({"url": f"/sprache/datei/{g}", "geraeusch": True} if g else None)
        teile.append(_teil(text_tests(_ch(stimme), n, d["tests"]), stimme))
    satz = []
    if an("begruessung"):
        satz.append(text_begruessung(_ch(stimme), n))
    if an("erinnerungen"):
        satz.append(text_erinnerungen(_ch(stimme), n, d))
    if satz:
        teile.insert(0, _teil(" ".join(satz), stimme))
    return teile, stimme


# ---------------------------------------------------------------------------------------------------- Seiten & Adressen
@A.app.route("/sprache/datei/<name>")
def sprache_datei(name):
    if not (_ist_wand() or current_user.is_authenticated):
        abort(403)
    if _re.fullmatch(r"g_[a-z]+\.wav", name):
        pfad = GERAEUSCHE / name[2:]
    elif _re.fullmatch(r"[0-9a-f]{20}\.wav", name):
        pfad = CACHE / name
    else:
        abort(404)
    if not pfad.exists():
        abort(404)
    return send_file(pfad, mimetype="audio/wav", max_age=86400)


@A.app.route("/sprache/anlass", methods=["POST"])
def sprache_anlass():
    """Der Wandbildschirm fragt: Soll ich jetzt etwas sagen? → {teile:[{url}], stimme} oder {aus: true}."""
    d = request.get_json(silent=True) or {}
    anlass = d.get("anlass", "")
    if not _ist_wand() or ruhezeit():
        return jsonify({"aus": True})
    ich = current_user if current_user.is_authenticated else None
    pid, n = (ich.id, ich.name.split(" ")[0]) if ich else (None, "")
    if anlass == "anmeldung" and ich:
        teile, stimme = ablauf_anmeldung(pid, ich.name)
        return _antwort(teile, stimme)
    if anlass == "spiel" and not ich and str(d.get("person_id") or "").isdigit():   # am Wandbildschirm gewählter Spieler
        z = next((x for x in _personen_namen() if x["id"] == int(d["person_id"])), None)
        if z:
            pid, n = z["id"], z["name"].split(" ")[0]
    stimme = stimme_fuer_anlass({"spiel": "spiele", "kachel": "kacheln"}.get(anlass, anlass), pid)
    if anlass == "morgen" and an("morgen"):
        return _antwort(*ablauf_morgen())
    if anlass == "spiel" and an("spiele"):
        try:
            punkte = int(d.get("punkte") or 0)
        except (TypeError, ValueError):
            punkte = 0
        return _antwort([_teil(text_spiel(_ch(stimme), n, punkte, bool(d.get("rekord"))), stimme)], stimme)
    if anlass == "kachel" and an("kacheln"):
        titel = str(d.get("titel") or "")[:80]
        art = kachel_art(titel, str(d.get("emoji") or "")[:8])
        g = geraeusch({"urlaub": "meer", "geburtstag": "fanfare", "weihnachten": "ding"}.get(art, "ding"))
        teile = [{"url": f"/sprache/datei/{g}", "geraeusch": True, "parallel": art == "urlaub"} if g else None,
                 _teil(text_kachel(_ch(stimme), titel, d.get("tage"), str(d.get("richtung") or ""), art), stimme)]
        return _antwort(teile, stimme)
    if anlass == "petzen" and an("petzen") and ich and not ich.ist_eltern:
        return _antwort([_teil(text_petzen(_ch(stimme), n), stimme)], stimme)
    return jsonify({"aus": True})


@A.app.route("/sprache/probe", methods=["POST"])
def sprache_probe():
    if not (_ist_wand() or current_user.is_authenticated):
        abort(403)
    s = (request.get_json(silent=True) or {}).get("stimme", "")
    if s not in STIMMEN:
        abort(404)
    return _antwort([_teil(text_probe(s), s)], s)


@A.app.route("/sprache-toene", methods=["GET", "POST"])
@login_required
def sprache_toene():
    if request.method == "POST":
        f = request.form
        werte = {}
        if f.get("meine_stimme") in STIMMEN:
            werte[f"sprache_stimme_{current_user.id}"] = f["meine_stimme"]
        if current_user.ist_eltern:
            werte["sprache_an"] = "1" if f.get("an") else "0"
            for k, _, _ in ANLAESSE:
                werte["sprache_" + k] = "1" if f.get(k) else "0"
                v = f.get("anlass_stimme_" + k, "")
                werte["sprache_anlass_" + k] = v if v in STIMMEN else ""
            if f.get("familie") in STIMMEN:
                werte["sprache_stimme_familie"] = f["familie"]
            for k in ("ruhe_von", "ruhe_bis"):
                if _re.fullmatch(r"\d{2}:\d{2}", f.get(k, "")):
                    werte["sprache_" + k] = f[k]
            werte["sprache_edge"] = "1" if f.get("edge") else "0"
            werte["sprache_begruessung_lustig"] = "1" if f.get("begruessung_lustig") else "0"   # 01.12.2026: Standard aus
            werte["spiel_toene"] = "1" if f.get("spiel_toene") else "0"   # 🎵 Spiel-Töne (29.11.2026), nur Eltern
            for k in STIMMEN:   # 🏛 Raum je Stimme (27.11.2026)
                werte["sprache_raum_" + k] = "1" if f.get("raum_" + k) else "0"
            if f.get("laut", "").isdigit():
                werte["sprache_laut"] = str(max(10, min(100, int(f["laut"]))))
            for p in _personen_namen():
                if p["id"] == current_user.id and f.get("meine_stimme") in STIMMEN:
                    continue   # die eigene Wahl („meine Stimme“) hat Vorrang
                v = f.get(f"stimme_{p['id']}", "")
                if v in STIMMEN or v == "":
                    werte[f"sprache_stimme_{p['id']}"] = v
        _einst_setzen(werte)
        from flask import flash
        flash("🔊 Gespeichert.")
        return _redirect("/sprache-toene")
    return render_template("neu_sprache_toene.html", stimmen=STIMMEN, anlaesse=ANLAESSE,
                           schalter={k: an_roh(k) for k, _, _ in ANLAESSE}, an_alles=_einst("sprache_an", "1") == "1",
                           anlass_stimmen={k: _einst("sprache_anlass_" + k, "") for k, _, _ in ANLAESSE},
                           edge_an=_einst("sprache_edge", "0") == "1", lustig=_einst("sprache_begruessung_lustig", "0") == "1", spiel_toene_an=_einst("spiel_toene", "1") == "1",
                           raum={k: raum_an(k) for k in STIMMEN},
                           familie=_einst("sprache_stimme_familie", "butler"), meine=stimme_fuer(current_user.id),
                           ruhe_von=_einst("sprache_ruhe_von", "21:00"), ruhe_bis=_einst("sprache_ruhe_bis", "07:00"),
                           laut=_einst("sprache_laut", "85"), personen=_personen_namen(),
                           person_stimmen={p["id"]: _einst(f"sprache_stimme_{p['id']}", "") for p in _personen_namen()})


def an_roh(anlass):
    return _einst("sprache_" + anlass, "1") == "1"


def _personen_namen():
    con = db.verbindung()
    try:
        return [dict(z) for z in con.execute("SELECT id, name, emoji FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name")]
    finally:
        con.close()


# Begrüßung: nach dem Anmelden am Wandbildschirm einmal sprechen (die nächste Seite fragt /sprache/anlass „anmeldung“)
def _merken_begruessen(sender, user, **_):
    try:
        if _ist_wand():
            session["sprache_hallo"] = 1
    except Exception:
        pass


from flask_login import user_logged_in as _user_logged_in  # noqa: E402
_user_logged_in.connect(_merken_begruessen, A.app)


def sprache_hallo():
    """Für die Vorlage: einmalig True direkt nach dem Anmelden am Wandbildschirm."""
    try:
        return bool(session.pop("sprache_hallo", None))
    except Exception:
        return False


# 🎵 Spiel-Töne (29.11.2026, Wunsch Papa „bei allen Spielen passende Töne – richtig schöne“): Die Klänge selbst erzeugt
# static/spiel_toene.js im Browser. Hier nur die Regeln dafür: eigener Schalter spiel_toene (Standard an), gekoppelt an
# Modul „Stimme“ (sprache_an), Lautstärke wie die Sprache, Ruhezeit wie die Sprache (Browser rechnet von/bis selbst nach).
def spiel_ton_daten():
    try:
        laut = max(10, min(100, int(_einst("sprache_laut", "85") or 85)))
    except (TypeError, ValueError):
        laut = 85
    return {"an": _einst("spiel_toene", "1") != "0", "sprache": _einst("sprache_an", "1") != "0", "laut": laut,
            "ruhe_von": _einst("sprache_ruhe_von", "21:00"), "ruhe_bis": _einst("sprache_ruhe_bis", "07:00"), "ruhe": ruhezeit()}


@A.app.route("/sprache/spieltoene.json")
def sprache_spieltoene():
    """Der Wandbildschirm fragt beim Spielstart: Dürfen Spiel-Töne klingen? (gleiche Daten wie in der Seite)"""
    if not (_ist_wand() or current_user.is_authenticated):
        abort(403)
    return jsonify(spiel_ton_daten())


A.app.jinja_env.globals.update(sprache_hallo=sprache_hallo, sprache_stimmen=STIMMEN, spiel_ton_daten=spiel_ton_daten,
                               sprache_namen={k: v["name"].upper() for k, v in STIMMEN.items()})



# ======================================================================================================================
# 🎛 Stimmen-Labor (26.11.2026, Wunsch Papa): Stimmen mit Schiebereglern ausprobieren und einstellen – eigener Text,
# Grundstimme, Tempo, Tonhöhe, Tiefen/Höhen, Hall + Raum + Vorverzögerung, Echo, Roboter, Verzerrung, Hoch-/Tiefpass.
# „Speichern als …“ (nur Eltern) legt die Einstellung auf eine der Stimmen – sie klingt dann überall so.
# ======================================================================================================================
import json as _json  # noqa: E402

LABOR_REGLER = [   # schluessel, Beschriftung, min, max, schritt, standard, Einheit
    ("tempo", "🏃 Tempo", 0.5, 1.8, 0.05, 1.0, "×"),
    ("tonhoehe", "🎚 Tonhöhe", -800, 800, 20, 0, "Cent"),
    ("bass", "🔈 Tiefen", -12, 12, 1, 0, "dB"),
    ("hoehen", "🔊 Höhen", -12, 12, 1, 0, "dB"),
    ("hall", "⛪ Hall", 0, 100, 1, 0, "%"),
    ("raum", "🏟 Raumgröße", 0, 100, 1, 50, "%"),
    ("vorhall", "⏱ Hall-Verzögerung", 0, 200, 5, 0, "ms"),
    ("echo_ms", "🏔 Echo-Abstand", 0, 600, 10, 0, "ms"),
    ("echo", "🔁 Echo-Stärke", 0, 0.9, 0.05, 0, ""),
    ("roboter", "🤖 Roboter", 0, 100, 1, 0, "%"),
    ("verzerrung", "⚡ Verzerrung", 0, 20, 1, 0, ""),
    ("hochpass", "📻 Hochpass (Funk)", 0, 1200, 20, 0, "Hz"),
    ("tiefpass", "🧱 Tiefpass (gedämpft)", 1500, 12000, 100, 12000, "Hz"),
]
_STANDARD = {r[0]: r[5] for r in LABOR_REGLER}


def labor_modelle():
    """Alle Grundstimmen: Piper (deutsch, mit Sprechweisen/Sprechern) + Kokoro (britisch)."""
    liste = []
    dateien = sorted(list((ORDNER / "stimmen").glob("*.onnx")) + list((ORDNER / "schwarm_voice" / "modelle").glob("de_DE-*.onnx")))
    for d in dateien:
        sprecher = []
        try:
            m = _json.loads(d.with_suffix(".onnx.json").read_text(encoding="utf-8")).get("speaker_id_map") or {}
            sprecher = sorted(m.items(), key=lambda x: x[1])
        except Exception:
            pass
        liste.append({"id": d.stem, "name": "🇩🇪 " + d.stem.replace("de_DE-", "").replace("_", " "), "art": "piper",
                      "pfad": str(d.relative_to(ORDNER)), "sprecher": [[n, i] for n, i in sprecher][:240]})
    return liste


def _zahl(p, k):
    for r in LABOR_REGLER:
        if r[0] == k:
            try:
                return max(r[2], min(r[3], float(p.get(k, r[5]))))
            except (TypeError, ValueError):
                return r[5]
    return 0


def labor_daten(p):
    """Regler-Werte → Stimm-Daten für erzeugen() (Piper/Kokoro + sox-Effektkette)."""
    modelle = {m["id"]: m for m in labor_modelle()}
    m = modelle.get(str(p.get("modell", ""))) or modelle.get("de_DE-thorsten-medium") or next(iter(modelle.values()))
    tempo = _zahl(p, "tempo")
    d = {"fx": ""}
    if m["art"] == "kokoro":
        d.update(engine="kokoro", modell=m["id"].split(":", 1)[1], tempo=round(tempo, 2))
    else:
        extra = ["--length-scale", "%.3f" % (1 / tempo)]
        if m["sprecher"] and str(p.get("sprecher", "")).isdigit():
            extra += ["--speaker", str(int(p["sprecher"]))]
        d.update(pfad=m["pfad"], extra=extra)
    f = []
    if _zahl(p, "tonhoehe"):
        f += ["pitch", str(int(_zahl(p, "tonhoehe")))]
    if _zahl(p, "bass"):
        f += ["bass", "%+d" % int(_zahl(p, "bass"))]
    if _zahl(p, "hoehen"):
        f += ["treble", "%+d" % int(_zahl(p, "hoehen"))]
    if _zahl(p, "hochpass") >= 20:
        f += ["highpass", str(int(_zahl(p, "hochpass")))]
    if _zahl(p, "tiefpass") < 12000:
        f += ["lowpass", str(int(_zahl(p, "tiefpass")))]
    if _zahl(p, "verzerrung"):
        f += ["overdrive", str(int(_zahl(p, "verzerrung")))]
    r = _zahl(p, "roboter")
    if r:
        f += ["flanger", "0", "2", "0", str(int(r * 0.7)), "0.5", "sine"]
        if r > 30:
            f += ["tremolo", str(int(20 + r / 2)), str(int(r * 0.6))]
    if _zahl(p, "echo") and _zahl(p, "echo_ms"):
        f += ["echo", "0.8", "0.9", str(int(_zahl(p, "echo_ms"))), "%.2f" % _zahl(p, "echo")]
    if _zahl(p, "hall"):
        f += ["reverb", str(int(_zahl(p, "hall"))), "50", str(int(_zahl(p, "raum"))), "100", str(int(_zahl(p, "vorhall"))), "0"]
    d["fx"] = " ".join(f)
    return d


def stimm_daten(stimme):
    """Stimm-Daten einer Stimme – mit den im Labor gespeicherten Einstellungen, falls vorhanden."""
    s = STIMMEN.get(stimme) or STIMMEN["butler"]
    eigen = _einst("sprache_eigen_" + stimme, "") if stimme in STIMMEN else ""
    ersatz = _einst("sprache_ersatz_" + stimme, "") if stimme in STIMMEN and not eigen else ""
    if ersatz:   # 🎙 Testlabor 27.11.: nur der Ersatz für fehlende Sätze ändert sich, die Bibliothek (hq) bleibt
        try:
            return {**s, **sofort_daten(_json.loads(ersatz))}
        except Exception:
            pass
    if s.get("hq") and not eigen and not stimme.startswith("eigen_"):   # ⚡ 28.11.: sonst Pocket mit der Vorlage der Figur
        v = figur_vorlage(stimme)
        if v:
            return {**s, "pocket_ersatz": v}
    if eigen:
        try:
            basis = {k: s[k] for k in ("name", "emoji", "art") if k in s}
            basis.update(charakter=s.get("charakter", stimme), anim=s.get("anim", stimme))
            return {**basis, **labor_daten(_json.loads(eigen))}
        except Exception:
            pass
    return s


def _modell_id(s):
    if s.get("engine") == "kokoro":
        return "kokoro:" + s["modell"]
    return _Pfad(s["pfad"]).stem if s.get("pfad") else s.get("modell", "")


@A.app.route("/sprache/labor")
@login_required
def sprache_labor():
    return render_template("neu_sprache_labor.html", stimmen=STIMMEN, regler=LABOR_REGLER, modelle=labor_modelle())


@A.app.route("/sprache/labor/stimme/<k>")
@login_required
def sprache_labor_stimme(k):
    """Gespeicherte Labor-Einstellung einer Stimme – sonst neutral mit ihrer Grundstimme."""
    if k not in STIMMEN:
        abort(404)
    eigen = _einst("sprache_eigen_" + k, "")
    if eigen:
        try:
            return jsonify({"eigen": True, "p": _json.loads(eigen)})
        except Exception:
            pass
    return jsonify({"eigen": False, "p": {**_STANDARD, "modell": _modell_id(STIMMEN[k])}})


@A.app.route("/sprache/labor/hoeren", methods=["POST"])
@login_required
def sprache_labor_hoeren():
    d = request.get_json(silent=True) or {}
    text = str(d.get("text") or "")[:300] or "Hallo, so klinge ich."
    name = erzeugen(text, "labor", labor_daten(d.get("p") or {}))
    if not name:
        return jsonify({"fehler": "Das hat nicht geklappt – bitte andere Einstellung probieren."}), 500
    ziel = d.get("ziel") if d.get("ziel") in STIMMEN else "butler"
    return jsonify({"stimme": ziel, "anim": STIMMEN[ziel].get("anim", ziel), "teile": [{"url": "/sprache/datei/" + name, "text": text}],
                    "laut": int(_einst("sprache_laut", "85") or 85)})


@A.app.route("/sprache/labor/speichern", methods=["POST"])
@login_required
def sprache_labor_speichern():
    if not current_user.ist_eltern:
        return jsonify({"fehler": "Speichern dürfen nur Mama und Papa."}), 403
    d = request.get_json(silent=True) or {}
    k = d.get("ziel")
    if k not in STIMMEN:
        abort(404)
    if d.get("zuruecksetzen"):
        _einst_setzen({"sprache_eigen_" + k: ""})
        return jsonify({"ok": True, "text": STIMMEN[k]["name"] + " klingt wieder wie am Anfang."})
    roh = d.get("p") or {}
    p = {kk: _zahl(roh, kk) for kk in _STANDARD}
    p["modell"] = str(roh.get("modell", ""))[:60]
    p["sprecher"] = str(roh.get("sprecher", ""))[:5]
    _einst_setzen({"sprache_eigen_" + k: _json.dumps(p)})
    return jsonify({"ok": True, "text": "Gespeichert: " + STIMMEN[k]["name"] + " klingt jetzt überall so."})



# ----------------------------------------------------------------------------------------------------------------------
# ☀️ Morgen-Briefing (26.11.2026): einmal am Tag, am Morgen beim ersten Antippen des Wandbildschirms – Datum, Termine aller,
# Geburtstage (mit Fanfare) und Stundenplan-Änderungen (❌ Ausfall / 🔄 Vertretung aus WebUntis).
# ----------------------------------------------------------------------------------------------------------------------
_WOCHENTAG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
_MONAT = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]


def familien_termine_heute():
    """29.11.2026: Termine des Tages OHNE Person (Familien-Termine), noch ausstehend, mit Uhrzeit: [("18:00", "Grillen")].
    Das Morgen-Briefing liest sie EINMAL vor („Für alle: …“) – die Runde je Person enthält sie nicht (nur_eigene)."""
    jetzt = _datetime.now()
    try:
        return [(t["start"][11:16], t["titel"])
                for t in KT.termine_zeitraum(jetzt.date(), jetzt.date(), mit_extern=False, nur_mit_uhrzeit=True)
                if not t["personen"] and t["start"][11:16] >= jetzt.strftime("%H:%M")]
    except Exception:
        return []


def morgen_text(stimme):
    heute = _date.today()
    teile = [f"Guten Morgen! Heute ist {_WOCHENTAG[heute.weekday()]}, der {heute.day}. {_MONAT[heute.month - 1]}."]
    termine, geburtstag, aenderung = [], [], []
    fuer_alle = [f"um {z}: {t}" for z, t in familien_termine_heute()]
    for pz in _personen_namen():
        vor = pz["name"].split(" ")[0]
        try:
            for z, t in daten_heute(pz["id"], nur_eigene=True)["termine"]:   # je Person nur die eigenen (sonst doppelt)
                termine.append(f"{vor} um {z}: {t}")
        except Exception:
            pass
    con = db.verbindung()
    try:
        for g in A.alle_geburtstage(con):
            if g.get("monat") == heute.month and g.get("tag") == heute.day:
                geburtstag.append(g["name"].split(" ")[0])
        for e in con.execute("SELECT e.titel, p.name AS pname FROM externe_termine e JOIN kalender_quellen q ON q.id = e.quelle_id "
                             "LEFT JOIN personen p ON p.id = q.person_id WHERE q.url LIKE 'webuntis://%' AND substr(e.start,1,10) = ? "
                             "AND (e.titel LIKE '❌%' OR e.titel LIKE '🔄%') ORDER BY e.start", (heute.isoformat(),)):
            was = _re.sub(r"^[❌🔄]\s*(Entfällt:)?\s*", "", e["titel"] or "").split("·")[0].strip()
            aenderung.append(f"{(e['pname'] or '').split(' ')[0]}: {was} {'fällt aus' if (e['titel'] or '').startswith('❌') else 'ist geändert'}")
    except Exception:
        pass
    finally:
        con.close()
    if geburtstag:
        teile.append("Heute hat " + " und ".join(geburtstag) + " Geburtstag! Alles Gute!")
    if fuer_alle:   # 29.11.2026: Familien-Termine einmal vorweg, nicht je Person doppelt
        teile.append("Für alle: " + ". ".join(fuer_alle[:4]) + ".")
    if termine:
        teile.append("Heute steht an: " + ". ".join(termine[:6]) + ".")
    elif not fuer_alle:
        teile.append("Heute stehen keine Termine an.")
    if aenderung:
        teile.append("Stundenplan-Änderungen: " + ". ".join(aenderung[:4]) + ".")
    if stimme in ("schwarm", "emma"):
        teile.append("Und jetzt raus mit euch. Ich brauche Ruhe.")
    return " ".join(teile), bool(geburtstag)


def ablauf_morgen():
    """Nur einmal pro Tag, nur bis 11 Uhr."""
    heute = _date.today().isoformat()
    if _einst("sprache_morgen_tag", "") == heute or _datetime.now().hour >= 11:
        return [], "butler"
    _einst_setzen({"sprache_morgen_tag": heute})
    stimme = stimme_fuer_anlass("morgen")
    text, feier = morgen_text(_ch(stimme))
    teile = []
    if feier:
        g = geraeusch("fanfare")
        teile.append({"url": f"/sprache/datei/{g}", "geraeusch": True} if g else None)
    teile.append(_teil(text, stimme))
    return teile, stimme


# ======================================================================================================================
# 🎙 Stimmen-Testlabor (27.11.2026, Papa: „Stellschrauben … Seite zum Testen unter System“) – Seite: bereich_stimmen_test.py
#   Sofort-Stimme = Piper direkt auf dem Kalender-Rechner (jeder Satz in ~1 s) – wird als ERSATZ einer Stimme gespeichert,
#                   spricht nur, solange die Grafikkarte einen Satz noch nicht fertig hat.
#   Grafikkarten-Stimme = fertige Bibliotheks-Sätze nachträglich verstellen (Tempo, Tonhöhe getrennt per rubberband).
# ======================================================================================================================
SOFORT_REGLER = [   # schluessel, Beschriftung, min, max, schritt, standard, Einheit, Erklärung
    ("tempo", "🏃 Tempo", 0.6, 1.6, 0.05, 1.0, "×", "schneller oder langsamer sprechen"),
    ("lebendig", "🎭 Lebendigkeit", 0, 1.2, 0.05, 0.667, "", "wenig = starr wie ein Roboter, viel = lebhafter, aber unruhiger"),
    ("rhythmus", "🥁 Sprechrhythmus", 0, 1.5, 0.05, 0.8, "", "wenig = jede Silbe gleich lang, viel = natürlicher, ungleichmäßiger"),
    ("satzpause", "⏸ Pause nach jedem Satz", 0, 1.2, 0.05, 0.22, "s", "wie lange nach Punkt oder Fragezeichen Ruhe ist"),
    ("tonhoehe", "🎚 Tonhöhe", -8, 8, 0.5, 0, "Halbtöne", "minus = tiefer und brummiger, plus = höher"),
    ("bass", "🔈 Tiefen", -12, 12, 1, 0, "dB", "mehr = voller und wärmer"),
    ("hoehen", "🔊 Höhen", -12, 12, 1, 0, "dB", "mehr = klarer, weniger = dumpfer"),
    ("hall", "⛪ Hall", 0, 100, 1, 0, "%", "wie stark es im Raum nachklingt"),
]
GROSS_REGLER = [
    ("tempo", "🏃 Tempo", 0.7, 1.4, 0.05, 1.0, "×", "schneller/langsamer – die Stimme wird dabei NICHT höher oder tiefer"),
    ("tonhoehe", "🎚 Tonhöhe", -6, 6, 0.5, 0, "Halbtöne", "tiefer/höher – das Tempo bleibt gleich"),
    ("bass", "🔈 Tiefen", -12, 12, 1, 0, "dB", "mehr = voller und wärmer"),
    ("hoehen", "🔊 Höhen", -12, 12, 1, 0, "dB", "mehr = klarer, weniger = dumpfer"),
    ("raum", "🏛 Raum-Stärke", 0, 100, 1, 33, "%", "wie viel Raumklang – wirkt nur, wenn der Raum-Schalter der Stimme an ist"),
]


def _wert(regler, p, k):
    for r in regler:
        if r[0] == k:
            try:
                return max(r[2], min(r[3], float((p or {}).get(k, r[5]))))
            except (TypeError, ValueError):
                return r[5]
    return 0


def regler_werte(regler, roh):
    """Nur bekannte Regler, in ihren Grenzen (fürs Speichern)."""
    return {r[0]: _wert(regler, roh, r[0]) for r in regler}


def _klang_kette(p, regler):
    """Tempo/Tonhöhe/Tiefen/Höhen → ffmpeg-Filter (Liste). Tempo hier nur bei Grafikkarten-Sätzen (Piper hat eigenes Tempo)."""
    f = []
    t = _wert(regler, p, "tempo") if regler is GROSS_REGLER else 1.0
    ht = _wert(regler, p, "tonhoehe")
    if ht or abs(t - 1.0) > 0.001:
        f.append("rubberband=tempo=%.3f:pitch=%.4f" % (t, 2 ** (ht / 12)))
    if _wert(regler, p, "bass"):
        f.append("bass=g=%d" % _wert(regler, p, "bass"))
    if _wert(regler, p, "hoehen"):
        f.append("treble=g=%d" % _wert(regler, p, "hoehen"))
    return f


def sofort_daten(p):
    """Regler der Sofort-Stimme → Stimm-Daten für erzeugen() (Piper + ffmpeg-Kette)."""
    p = p or {}
    modelle = {m["id"]: m for m in labor_modelle()}
    m = modelle.get(str(p.get("modell", ""))) or modelle.get("de_DE-thorsten-medium") or next(iter(modelle.values()))
    extra = ["--length-scale", "%.3f" % (1 / _wert(SOFORT_REGLER, p, "tempo")),
             "--noise-w-scale", "%.3f" % _wert(SOFORT_REGLER, p, "rhythmus")]
    if m["sprecher"] and str(p.get("sprecher", "")).isdigit():
        extra += ["--speaker", str(int(p["sprecher"]))]
    fx = ["anull"] + _klang_kette(p, SOFORT_REGLER)
    h = _wert(SOFORT_REGLER, p, "hall")
    if h:
        fx.append("aecho=0.8:0.85:40|75|120:%.3f|%.3f|%.3f" % (h * 0.004, h * 0.003, h * 0.002))
    return {"pfad": m["pfad"], "extra": extra, "noise": "%.3f" % _wert(SOFORT_REGLER, p, "lebendig"), "ffmpeg": True,
            "fx": ",".join(fx), "cinema": "", "satzpause": "%.2f" % _wert(SOFORT_REGLER, p, "satzpause")}


def gross_einstellung(stimme):
    try:
        return _json.loads(_einst("sprache_hqfx_" + stimme, "") or "{}")
    except Exception:
        return {}


def sofort_einstellung(stimme):
    try:
        return _json.loads(_einst("sprache_ersatz_" + stimme, "") or "{}")
    except Exception:
        return {}


def bibliothek_saetze(stimme, grenze=80):
    """Sätze, die die Grafikkarte für diese Stimme schon fertig hat (aus vorrat.jsonl/warteschlange.jsonl)."""
    hq = (STIMMEN.get(stimme) or {}).get("hq")
    if not hq:
        return []
    saetze = []
    for liste in ("vorrat.jsonl", "warteschlange.jsonl"):
        try:
            for z in (BIBLIOTHEK / liste).read_text(encoding="utf-8").splitlines():
                if f'"{hq}"' in z:
                    a = _json.loads(z)
                    if a.get("hq") == hq and (BIBLIOTHEK / hq / a["datei"]).exists():
                        saetze.append(a["text"])
        except Exception:
            pass
    probe = text_probe(stimme)
    saetze = list(dict.fromkeys(([probe] if hq_datei(hq, probe).exists() else []) + saetze))
    return saetze[:grenze]


# ======================================================================================================================
# ⚡ Pocket TTS + 🎙 Vorlagen + 👪 eigene Stimmen (28.11.2026, Papa: „ausgesuchte und eingestellte Stimmen möchte ich als
# Eltern separat hinzufügen können … meine Stimme aufnehmen, auch übers Handy“)
#   Vorlage      = WAV-Probe (+ Text, wenn bekannt): erfundene Hörproben, eigene Aufnahmen (mit Einverständnis),
#                  von der Grafikkarte erfundene Stimmen. Liste: ~/ansage/vorlagen/vorlagen.json
#   Eigene Stimme = Vorlage/Grundstimme + Klang + Name/Emoji/Animation/Sprüche. Steht danach überall in der Stimmen-Auswahl.
#                  Gespeichert in der Einstellung „sprache_eigene“ (JSON-Liste), Schlüssel „eigen_<n>“.
# ======================================================================================================================
import urllib.request as _url  # noqa: E402
import time as _time  # noqa: E402

POCKET_URL = "http://127.0.0.1:8091"
VORLAGEN_ORDNER = ORDNER / "vorlagen"
VORLAGEN_LISTE = VORLAGEN_ORDNER / "vorlagen.json"
HOERPROBEN = _Pfad(_pwd.getpwuid(_os.getuid()).pw_dir) / "tts-service" / "hoerproben"
POCKET_STIMMEN = ["juergen", "giovanni", "rafael", "estelle", "alba", "lola", "daan", "marius", "javert", "anna", "vera",
                  "charles", "paul", "george", "mary", "jane", "michael", "eve"]
ANIMATIONEN = ["schwarm", "butler", "nova", "argus", "agent", "pixel", "autoki", "bordrechner", "laborki", "konsole", "kasten", "cyborg",
               "roboter", "grossrechner", "protokoll", "juwel", "riese"]
CHARAKTERE = {"butler": "höflich (wie Butler)", "schwarm": "frech (wie Schwarm)", "riese": "Berliner Schnauze (wie der Riese)",
              "juwel": "freundlich (wie Juwel)", "laborki": "sarkastisch (wie Labor-KI)", "cyborg": "knapp (wie Cyborg)",
              "autoki": "locker (wie Auto-KI)", "bordrechner": "ruhig (wie Stille)", "roboter": "bedrohlich (wie Roboter)",
              "konsole": "sachlich (Bordcomputer)", "pixel": "kindlich-fröhlich (wie Pixel)", "neutral": "neutral"}
POCKET_REGLER = [   # schluessel, Beschriftung, min, max, schritt, standard, Einheit, Erklärung
    ("lebendig", "🎭 Lebendigkeit", 0.05, 1.0, 0.05, 0.3, "", "wenig = ruhig und gleichmäßig, viel = lebhafter, aber manchmal wackelig"),
    ("tempo", "🏃 Tempo", 0.7, 1.4, 0.05, 1.0, "×", "schneller/langsamer, ohne höher/tiefer zu werden"),
    ("tonhoehe", "🎚 Tonhöhe", -6, 6, 0.5, 0, "Halbtöne", "minus = tiefer, plus = höher"),
    ("bass", "🔈 Tiefen", -12, 12, 1, 0, "dB", "mehr = voller und wärmer"),
    ("hoehen", "🔊 Höhen", -12, 12, 1, 0, "dB", "mehr = klarer, weniger = dumpfer"),
    ("hall", "⛪ Hall", 0, 100, 1, 0, "%", "wie stark es im Raum nachklingt"),
]


def _pocket_sprechen(text, s, ziel):
    roh = _json.dumps({"text": text, "stimme": s.get("pstimme") or "juergen", "vorlage": s.get("vorlage") or None,
                       "lebendigkeit": float(s.get("lebendig") or 0.3)}).encode()
    anfrage = _url.Request(POCKET_URL + "/sag", data=roh, headers={"Content-Type": "application/json"})
    with _url.urlopen(anfrage, timeout=60) as r:
        _Pfad(ziel).write_bytes(r.read())


def pocket_bereit():
    try:
        with _url.urlopen(POCKET_URL + "/status", timeout=2) as r:
            return bool(_json.loads(r.read()).get("ok"))
    except Exception:
        return False


def _pocket_kette(p):
    """Klang hinter Pocket: Tempo + Tonhöhe (rubberband), Tiefen, Höhen, Hall (aecho)."""
    f = ["anull"] + _klang_kette(p, GROSS_REGLER)   # GROSS_REGLER: Tempo mit rubberband
    h = _wert(POCKET_REGLER, p, "hall")
    if h:
        f.append("aecho=0.8:0.85:40|75|120:%.3f|%.3f|%.3f" % (h * 0.004, h * 0.003, h * 0.002))
    return ",".join(f)


def pocket_daten(p, vorlage=None, pstimme=None):
    """Regler → Stimm-Daten für erzeugen() mit Pocket."""
    p = p or {}
    return {"engine": "pocket", "vorlage": str(vorlage) if vorlage else "", "pstimme": pstimme if pstimme in POCKET_STIMMEN else "juergen",
            "lebendig": "%.2f" % _wert(POCKET_REGLER, p, "lebendig"), "ffmpeg": True, "fx": _pocket_kette(p), "cinema": ""}


# ---------------------------------------------------------------------------------------------------------- Vorlagen
def _vorlagen_eigene():
    try:
        return _json.loads(VORLAGEN_LISTE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _vorlagen_schreiben(liste):
    VORLAGEN_ORDNER.mkdir(parents=True, exist_ok=True)
    tmp = VORLAGEN_LISTE.with_suffix(".tmp")
    tmp.write_text(_json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(VORLAGEN_LISTE)


def vorlagen():
    """Alle Vorlagen: [{id, name, art, pfad, text}] – erfundene Hörproben der gewählten Stimmen + eigene."""
    liste = []
    for k, st in STIMMEN.items():   # erfundene: die Hörprobe, aus der die Stimme entstand (z. B. 14-e_Riese_*.wav)
        nr = (st.get("name") or "").split(" ")[0]
        if not _re.fullmatch(r"\d+-[a-z]", nr) or k.startswith("eigen_"):
            continue
        treffer = sorted(x for x in HOERPROBEN.glob(f"*/{nr}_*.wav") if "_raum" not in x.name) if HOERPROBEN.exists() else []
        if treffer:
            liste.append({"id": "probe_" + k, "name": f"{st.get('emoji', '')} {st['name']} (erfunden)", "art": "erfunden",
                          "pfad": str(treffer[0]), "text": ""})
    for v in _vorlagen_eigene():
        if (VORLAGEN_ORDNER / v.get("datei", "")).exists():
            liste.append({**v, "pfad": str(VORLAGEN_ORDNER / v["datei"])})
    return liste


def vorlage_finden(vid):
    return next((v for v in vorlagen() if v["id"] == vid), None)


def vorlage_neu(quelle, name, art, text="", von="", einverstanden=False):
    """WAV/MP3/M4A/… → saubere Vorlage (mono, 24 kHz, Stille vorn/hinten weg, höchstens 30 s, Lautheit angeglichen)."""
    VORLAGEN_ORDNER.mkdir(parents=True, exist_ok=True)
    vid = "v" + _datetime.now().strftime("%Y%m%d%H%M%S") + _hashlib.sha1(str(_time.time()).encode()).hexdigest()[:4]
    ziel = VORLAGEN_ORDNER / (vid + ".wav")
    _subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(quelle), "-ac", "1", "-t", "30", "-af",
                     "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1,areverse,"
                     "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.2,areverse,"
                     "highpass=f=70,loudnorm=I=-16:TP=-1.5,aresample=24000", str(ziel)],
                    capture_output=True, timeout=60, check=True)
    dauer = float(_subprocess.run(["soxi", "-D", str(ziel)], capture_output=True, text=True, timeout=10).stdout.strip() or 0)
    if dauer < 3:
        ziel.unlink(missing_ok=True)
        raise ValueError(f"Die Aufnahme ist zu kurz ({dauer:.1f} s) – bitte mindestens 5, besser 10–20 Sekunden sprechen.")
    liste = _vorlagen_eigene()
    liste.append({"id": vid, "name": str(name)[:60] or "Aufnahme", "art": art, "datei": ziel.name, "text": str(text)[:600],
                  "von": str(von)[:40], "einverstanden": bool(einverstanden), "datum": _datetime.now().strftime("%d.%m.%Y %H:%M"),
                  "dauer": round(dauer, 1)})
    _vorlagen_schreiben(liste)
    return vid


def vorlage_loeschen(vid):
    liste = _vorlagen_eigene()
    rest = [v for v in liste if v["id"] != vid]
    for v in liste:
        if v["id"] == vid:
            (VORLAGEN_ORDNER / v["datei"]).unlink(missing_ok=True)
    _vorlagen_schreiben(rest)
    return len(rest) != len(liste)


# ---------------------------------------------------------------------------------------------------- eigene Stimmen
EIGENE = "sprache_eigene"
_EIGEN_STAND = {"roh": None, "zeit": 0.0}


def eigene_liste():
    try:
        return _json.loads(_einst(EIGENE, "[]") or "[]")
    except Exception:
        return []


def _eigen_eintrag(e):
    """Gespeicherte eigene Stimme → Eintrag wie in STIMMEN."""
    basis = STIMMEN.get(e.get("basis") or "") if not str(e.get("basis") or "").startswith("eigen_") else None
    ch = e.get("charakter") if e.get("charakter") in CHARAKTERE else "neutral"
    eintrag = {"name": str(e.get("name") or "Eigene Stimme")[:40], "emoji": str(e.get("emoji") or "🎙")[:4],
               "art": "👪 eigene Stimme – " + str(e.get("beschreibung") or "von den Eltern eingestellt")[:120],
               "charakter": ch, "anim": e.get("anim") if e.get("anim") in ANIMATIONEN else "butler", "modell": "", "extra": [], "eigen": True}
    if e.get("quelle") == "piper":
        eintrag.update(sofort_daten(e.get("p") or {}))
    else:
        v = vorlage_finden(e.get("vorlage") or "")
        eintrag.update(pocket_daten(e.get("p") or {}, v["pfad"] if v else None, e.get("pstimme")))
    if basis and basis.get("hq"):   # Abwandlung einer Grafikkarten-Stimme: ihre fertigen Sätze + der eigene Klang
        eintrag["hq"] = basis["hq"]
    return eintrag


def eigene_auffrischen(sofort=False):
    """Eigene Stimmen in STIMMEN übernehmen (beide Kalender-Prozesse gleichen sich höchstens alle 5 s ab)."""
    if not sofort and _time.time() - _EIGEN_STAND["zeit"] < 5:
        return
    _EIGEN_STAND["zeit"] = _time.time()
    roh = _einst(EIGENE, "[]")
    if roh == _EIGEN_STAND["roh"] and not sofort:
        return
    _EIGEN_STAND["roh"] = roh
    for k in [k for k in STIMMEN if k.startswith("eigen_")]:
        del STIMMEN[k]
    for e in eigene_liste():
        if str(e.get("id", "")).startswith("eigen_"):
            try:
                STIMMEN[e["id"]] = _eigen_eintrag(e)
            except Exception as x:   # noqa: BLE001
                print("Sprache: eigene Stimme fehlerhaft:", e.get("id"), x)
    A.app.jinja_env.globals["sprache_namen"] = {k: v["name"].upper() for k, v in STIMMEN.items()}


def eigene_speichern(e):
    """Neue (ohne id) oder geänderte eigene Stimme speichern → Schlüssel."""
    liste = eigene_liste()
    if not e.get("id"):
        nr = 1 + max([int(x["id"].split("_")[1]) for x in liste if _re.fullmatch(r"eigen_\d+", str(x.get("id")))] or [0])
        e["id"] = f"eigen_{nr}"
        liste.append(e)
    else:
        liste = [e if x.get("id") == e["id"] else x for x in liste]
    werte = {EIGENE: _json.dumps(liste, ensure_ascii=False)}
    if e.get("basis") and e.get("gross") is not None:   # Klang auch auf die fertigen Grafikkarten-Sätze legen
        werte["sprache_hqfx_" + e["id"]] = _json.dumps(regler_werte(GROSS_REGLER, e["gross"]))
    _einst_setzen(werte)
    eigene_auffrischen(sofort=True)
    return e["id"]


def eigene_loeschen(k):
    liste = eigene_liste()
    rest = [x for x in liste if x.get("id") != k]
    _einst_setzen({EIGENE: _json.dumps(rest, ensure_ascii=False), "sprache_hqfx_" + k: ""})
    eigene_auffrischen(sofort=True)
    return len(rest) != len(liste)


@A.app.before_request
def _eigene_stimmen_abgleich():
    try:
        eigene_auffrischen()
    except Exception:
        pass


try:
    eigene_auffrischen(sofort=True)
except Exception:
    pass


_FIGUR_VORLAGEN = {"zeit": 0.0, "karte": {}}


def figur_vorlage(stimme):
    """Pfad der erfundenen Hörprobe, aus der die Figur entstand (für Pocket) – höchstens einmal pro Minute neu gesucht."""
    if _time.time() - _FIGUR_VORLAGEN["zeit"] > 60:
        _FIGUR_VORLAGEN["karte"] = {v["id"][6:]: v["pfad"] for v in vorlagen() if v["id"].startswith("probe_")}
        _FIGUR_VORLAGEN["zeit"] = _time.time()
    return _FIGUR_VORLAGEN["karte"].get(stimme)
