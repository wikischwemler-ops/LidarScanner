"""Updates über GitHub-Releases: prüfen, laden, Prüfsumme kontrollieren, Installer starten.

Ablauf wie bei den anderen Tools:
- Beim Start und danach höchstens einmal am Tag schaut das Programm still nach, ob es eine
  neuere Version gibt. Dann erscheint unten rechts der orange Knopf.
- „Nach Updates suchen“ prüft sofort. Gibt es eine neue Version, wird sie gleich geladen,
  gegen SHA256SUMS.txt geprüft und der Installer gestartet; das Programm beendet sich dafür.
  Der Installer zeigt seinen Assistenten und startet LidarScanner am Ende wieder.

Ein Release braucht einen Tag wie ``v1.2.0`` und als Anhänge den Installer
``LidarScanner-Setup-1.2.0.exe`` und ``SHA256SUMS.txt``. Ohne Internet passiert nichts.
Zum Testen gibt ``LIDARSCANNER_UPDATE_AS_VERSION=1.0.0`` eine ältere eigene Version vor.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import threading
import time
import urllib.request

from version import __version__

REPO = "wikischwemler-ops/LidarScanner"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
KENNUNG = {"User-Agent": "LidarScanner-Update", "Accept": "application/vnd.github+json"}
TAG = 24 * 60 * 60


def eigene_version() -> str:
    return os.environ.get("LIDARSCANNER_UPDATE_AS_VERSION") or __version__


def version_tupel(text: str) -> tuple[int, ...]:
    teile = []
    for t in text.strip().lstrip("vV").split("."):
        ziffern = "".join(c for c in t if c.isdigit())
        teile.append(int(ziffern) if ziffern else 0)
    return tuple(teile)


def auswerten(release: dict, jetzt: str | None = None) -> dict | None:
    """Infos zum Release, wenn es neuer ist als ``jetzt``: version, url, name, summen_url."""
    jetzt = jetzt or eigene_version()
    tag = release.get("tag_name") or ""
    if not tag or release.get("draft") or release.get("prerelease"):
        return None
    if version_tupel(tag) <= version_tupel(jetzt):
        return None
    setup, summen = None, None
    for anhang in release.get("assets", []):
        name = anhang.get("name", "")
        if name.lower().endswith(".exe") and "setup" in name.lower():
            setup = anhang
        elif name.upper() == "SHA256SUMS.TXT":
            summen = anhang
    if not setup:
        return None
    return dict(version=tag.lstrip("vV"), url=setup.get("browser_download_url", ""),
                name=setup.get("name", ""), summen_url=(summen or {}).get("browser_download_url", ""))


def summe_aus_liste(text: str, name: str) -> str | None:
    """Sucht in einer SHA256SUMS.txt die Prüfsumme für ``name``."""
    for zeile in text.splitlines():
        teile = zeile.strip().split()
        if len(teile) >= 2 and teile[-1].lstrip("*") == name and len(teile[0]) == 64:
            return teile[0].lower()
    return None


def _holen(url: str, zeitlimit: float) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": KENNUNG["User-Agent"]})
    with urllib.request.urlopen(req, timeout=zeitlimit) as antwort:
        return antwort.read()


def pruefen(zeitlimit: float = 6.0) -> tuple[str, dict | None]:
    """('neu', info) | ('aktuell', None) | ('fehler', None)."""
    try:
        req = urllib.request.Request(API, headers=KENNUNG)
        with urllib.request.urlopen(req, timeout=zeitlimit) as antwort:
            info = auswerten(json.load(antwort))
        return ("neu", info) if info else ("aktuell", None)
    except Exception:  # noqa: BLE001 - kein Netz, Grenze erreicht
        return "fehler", None


def herunterladen(info: dict, fortschritt=None) -> str:
    """Lädt den Installer, prüft ihn gegen SHA256SUMS.txt und gibt den Pfad zurück. Fehler: Exception."""
    url = info["url"]
    if not url.startswith("https://"):
        raise RuntimeError("ungültige Download-Adresse")
    erwartet = None
    if info.get("summen_url"):
        erwartet = summe_aus_liste(_holen(info["summen_url"], 30).decode("utf-8", "replace"), info["name"])
        if not erwartet:
            raise RuntimeError("SHA256SUMS.txt nennt den Installer nicht")
    ziel = os.path.join(tempfile.gettempdir(), info["name"] or "LidarScanner-Setup.exe")
    req = urllib.request.Request(url, headers={"User-Agent": KENNUNG["User-Agent"]})
    h = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=60) as antwort, open(ziel, "wb") as fh:
        gesamt = int(antwort.headers.get("Content-Length") or 0)
        geladen = 0
        while block := antwort.read(1 << 16):
            fh.write(block)
            h.update(block)
            geladen += len(block)
            if fortschritt and gesamt:
                fortschritt(geladen * 100 // gesamt)
    if erwartet and h.hexdigest() != erwartet:
        os.remove(ziel)
        raise RuntimeError("Prüfsumme stimmt nicht – Download verworfen")
    return ziel


def installer_starten(pfad: str) -> None:
    """Startet den Installer mit seinem Assistenten. Er schließt LidarScanner und startet es danach neu."""
    subprocess.Popen([pfad, "/CLOSEAPPLICATIONS"], close_fds=True)


# ----------------------------------------------------------------------------
# Hintergrund-Ablauf, für die GUI per Timer abfragbar
# ----------------------------------------------------------------------------
class Updater:
    """Zustände: ruhe, pruefe, aktuell, neu, lade, fehler, fertig (Installer läuft, Programm beenden)."""

    def __init__(self, stempel_datei: str | None = None):
        self.zustand = "ruhe"
        self.info: dict | None = None
        self.prozent = 0
        self.meldung = ""
        self._sperre = threading.Lock()
        self.stempel = stempel_datei or os.path.join(tempfile.gettempdir(), "lidarscanner-update-check.txt")

    def _setzen(self, zustand, meldung=""):
        with self._sperre:
            self.zustand, self.meldung = zustand, meldung

    def beschaeftigt(self) -> bool:
        return self.zustand in ("pruefe", "lade")

    def still_pruefen(self, erzwingen: bool = False) -> None:
        """Höchstens einmal am Tag: nur nachsehen, nichts laden."""
        if self.beschaeftigt() or self.zustand in ("neu", "fertig"):
            return
        try:
            letzte = float(open(self.stempel, encoding="utf-8").read().strip())
        except Exception:  # noqa: BLE001
            letzte = 0.0
        if not erzwingen and time.time() - letzte < TAG:
            return
        try:
            with open(self.stempel, "w", encoding="utf-8") as fh:
                fh.write(str(time.time()))
        except OSError:
            pass

        def lauf():
            status, info = pruefen()
            if status == "neu" and self.zustand in ("ruhe", "aktuell"):
                self.info = info
                self._setzen("neu")
        threading.Thread(target=lauf, daemon=True).start()

    def suchen_und_installieren(self) -> None:
        """Knopf „Nach Updates suchen“: prüfen und eine neue Version gleich installieren."""
        if self.beschaeftigt():
            return
        self._setzen("pruefe")

        def lauf():
            status, info = pruefen()
            if status == "fehler":
                self._setzen("fehler", "Keine Verbindung zu GitHub.")
            elif status == "aktuell":
                self._setzen("aktuell")
            else:
                self.info = info
                self._installieren()
        threading.Thread(target=lauf, daemon=True).start()

    def installieren(self) -> None:
        """Bekanntes Update laden und installieren (oranger Knopf)."""
        if self.beschaeftigt() or not self.info:
            return
        threading.Thread(target=self._installieren, daemon=True).start()

    def _installieren(self):
        self.prozent = 0
        self._setzen("lade")
        try:
            pfad = herunterladen(self.info, lambda p: setattr(self, "prozent", p))
            installer_starten(pfad)
            self._setzen("fertig")
        except Exception as e:  # noqa: BLE001
            self._setzen("fehler", f"Update fehlgeschlagen: {e}")
