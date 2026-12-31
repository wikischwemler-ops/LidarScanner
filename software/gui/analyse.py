"""Analysen aus den Rohdaten des LDS-007 – alle einzeln zuschaltbar.

Der Rechenteil (Analysator) kommt ohne Qt aus und lässt sich mit Mitschnitten testen.
Die Anzeige besteht aus Ebenen auf dem Radar (AnalyseEbenen) und einem Feld mit
Schaltern und Ergebnissen (AnalyseFeld).

Analysen:
    grundriss   Wände per RANSAC aus dem gemittelten Scan, Länge, Abstand, Ebenheit, sichtbare Fläche
    karte       Belegungskarte: alle Treffer sammeln sich zu einer Karte (verblasst langsam)
    objekte     Punktgruppen im aktuellen Scan, Größe, nächstes Hindernis, größte freie Richtung
    bewegung    Hintergrund lernen, was näher ist = Bewegung; Person mit Spur und Geschwindigkeit
    heatmap     Aufenthaltsorte der erkannten Bewegung über die Zeit
    material    Signalstärke je Winkel als Ring: stark / schwach / kein Echo
    gesundheit  Rauschen, Drehzahl-Stabilität, Gültigkeit, Prüfsummen, Gesamturteil
"""
import math
import time
import warnings
from collections import deque

import numpy as np

ANALYSEN = [
    ("grundriss", "Grundriss && Raummaße"),
    ("karte", "Belegungskarte"),
    ("objekte", "Objekte && Freiraum"),
    ("bewegung", "Bewegung / Person"),
    ("heatmap", "Aufenthalts-Heatmap"),
    ("material", "Materialkarte"),
    ("gesundheit", "Gesundheitscheck"),
]

ANG = np.radians(np.arange(360))
COS, SIN = np.cos(ANG), np.sin(ANG)


# ----------------------------------------------------------------------------
# Rechenteil
# ----------------------------------------------------------------------------
def ransac_linien(pts, max_linien=8, toleranz=35.0, min_punkte=7, min_laenge=250.0,
                  luecke=400.0, versuche=300, rng=None):
    """Sucht gerade Wandstücke in einer Punktmenge (N×2, mm). Gibt Liste von dicts zurück."""
    rng = rng or np.random.default_rng(1)
    pts = np.asarray(pts, float)
    linien = []
    for _ in range(max_linien):
        if len(pts) < min_punkte:
            break
        i = rng.integers(0, len(pts), versuche)
        j = rng.integers(0, len(pts), versuche)
        v = pts[j] - pts[i]
        lang = np.hypot(v[:, 0], v[:, 1])
        ok = lang > 150
        if not ok.any():
            break
        i, v, lang = i[ok], v[ok], lang[ok]
        n = np.stack([-v[:, 1], v[:, 0]], 1) / lang[:, None]
        # Abstand aller Punkte zu allen Kandidaten-Geraden
        dist = np.abs(np.einsum("kj,knj->kn", n, pts[None, :, :] - pts[i][:, None, :]))
        anzahl = (dist < toleranz).sum(1)
        best = int(np.argmax(anzahl))
        drin = dist[best] < toleranz
        if drin.sum() < min_punkte:
            break
        q = pts[drin]
        mitte = q.mean(0)
        _, _, vt = np.linalg.svd(q - mitte)
        richtung, normale = vt[0], np.array([-vt[0][1], vt[0][0]])
        t = (q - mitte) @ richtung
        ordnung = np.argsort(t)
        ts = t[ordnung]
        start = 0
        grenzen = list(np.where(np.diff(ts) > luecke)[0] + 1) + [len(ts)]
        for ende in grenzen:
            if ende - start >= min_punkte:
                p1, p2 = mitte + richtung * ts[start], mitte + richtung * ts[ende - 1]
                laenge = float(np.hypot(*(p2 - p1)))
                if laenge >= min_laenge:
                    seg = q[ordnung[start:ende]]
                    rms = float(np.sqrt(np.mean(((seg - mitte) @ normale) ** 2)))
                    d = p2 - p1
                    abstand = abs(p1[0] * d[1] - p1[1] * d[0]) / max(laenge, 1e-9)
                    linien.append(dict(p1=p1, p2=p2, laenge=laenge, rms=rms, abstand=abstand,
                                       punkte=int(ende - start)))
            start = ende
        pts = pts[~drin]
    linien.sort(key=lambda l: -l["laenge"])
    return linien


def gruppen(dist, max_sprung=250.0, min_punkte=3):
    """Teilt einen Scan (360 Werte, NaN = ungültig) in zusammenhängende Punktgruppen."""
    ok = ~np.isnan(dist)
    out, cur = [], []
    for a in range(360):
        if not ok[a]:
            if len(cur) >= min_punkte:
                out.append(cur)
            cur = []
            continue
        if cur:
            b = cur[-1]
            pa = np.array([dist[a] * COS[a], dist[a] * SIN[a]])
            pb = np.array([dist[b] * COS[b], dist[b] * SIN[b]])
            if np.hypot(*(pa - pb)) > max_sprung:
                if len(cur) >= min_punkte:
                    out.append(cur)
                cur = []
        cur.append(a)
    if len(cur) >= min_punkte:
        out.append(cur)
    # über 359°→0° verbinden
    if len(out) > 1 and out[0][0] == 0 and out[-1][-1] == 359:
        a, b = out[-1][-1], out[0][0]
        pa = np.array([dist[a] * COS[a], dist[a] * SIN[a]])
        pb = np.array([dist[b] * COS[b], dist[b] * SIN[b]])
        if np.hypot(*(pa - pb)) <= max_sprung:
            out[0] = out.pop() + out[0]
    return out


class Raster:
    """Quadratisches Raster um den Lidar für Karte und Heatmap."""

    def __init__(self, halb=6000, zelle=50):
        self.halb, self.zelle = halb, zelle
        self.n = int(2 * halb / zelle)
        self.feld = np.zeros((self.n, self.n), np.float32)

    def index(self, x, y):
        ix = ((np.asarray(x) + self.halb) / self.zelle).astype(int)
        iy = ((np.asarray(y) + self.halb) / self.zelle).astype(int)
        ok = (ix >= 0) & (ix < self.n) & (iy >= 0) & (iy < self.n)
        return ix[ok], iy[ok]

    def add(self, x, y, w=1.0):
        ix, iy = self.index(x, y)
        np.add.at(self.feld, (ix, iy), w)

    def leeren(self):
        self.feld[:] = 0


class Analysator:
    """Sammelt Umläufe und rechnet alle Analysen. aktiv: dict name -> bool."""

    PUFFER = 60            # Umläufe für Hintergrund, Mittelwert und Rauschen
    BEWEGUNG_MM = 150      # so viel näher als der Hintergrund gilt als Bewegung
    HINTERGRUND_MIN = 15   # Umläufe, bevor Bewegung erkannt wird

    def __init__(self):
        self.aktiv = {k: True for k, _ in ANALYSEN}
        self.karte = Raster()
        self.heat = Raster(zelle=100)
        self.reset()

    def reset(self):
        self.umlaeufe = deque(maxlen=self.PUFFER)
        self.intens = deque(maxlen=self.PUFFER)
        self.rpm = deque(maxlen=600)
        self.median = np.full(360, np.nan)
        self.streuung = np.full(360, np.nan)
        self.gueltig_anteil = np.zeros(360)
        self.int_mittel = np.full(360, np.nan)
        self.linien = []
        self.flaeche = 0.0
        self.objekte = []
        self.naechstes = None
        self.frei = None
        self.person = None
        self.spur = deque(maxlen=120)
        self.bewegt = np.zeros((0, 2))
        self.personen_ereignisse = 0
        self._person_vorher = False
        self._letzte_pos = None
        self.geschw = 0.0
        self._treffer = 0
        self._fehlt = 0
        self.gesund = {}
        self.karte.leeren()
        self.heat.leeren()
        self._t_hintergrund = 0.0

    # ---------------------------------------------------------------- Eingang
    def umlauf(self, dist, inten, rpm=None, t=None):
        """Einen vollständigen Umlauf übergeben (dist: 360 mm, NaN = ungültig)."""
        t = time.time() if t is None else t
        dist = np.array(dist, float)
        self.umlaeufe.append(dist)
        self.intens.append(np.array(inten, float))
        if rpm:
            self.rpm.append(rpm)
        if t - self._t_hintergrund > 1.0 or len(self.umlaeufe) < 5:
            self._hintergrund()
            self._t_hintergrund = t
            if self.aktiv["grundriss"]:
                self._grundriss()
        ok = ~np.isnan(dist)
        if self.aktiv["karte"]:
            self.karte.feld *= 0.995
            self.karte.add(dist[ok] * COS[ok], dist[ok] * SIN[ok])
        if self.aktiv["objekte"]:
            self._objekte(dist)
        if self.aktiv["bewegung"] or self.aktiv["heatmap"]:
            self._bewegung(dist, t)

    # ---------------------------------------------------------------- Teile
    def _hintergrund(self):
        if not self.umlaeufe:
            return
        D = np.array(self.umlaeufe)
        I = np.array(self.intens)
        ok = ~np.isnan(D)
        self.gueltig_anteil = ok.mean(0)
        with warnings.catch_warnings(), np.errstate(all="ignore"):
            warnings.simplefilter("ignore", RuntimeWarning)
            self.median = np.nanmedian(np.where(ok, D, np.nan), 0) if ok.any() else np.full(360, np.nan)
            self.streuung = np.nanstd(np.where(ok, D, np.nan), 0)
            self.int_mittel = np.nanmean(np.where(ok, I, np.nan), 0)
        wenig = ok.sum(0) < max(3, len(D) // 3)
        self.median[wenig] = np.nan
        self.streuung[wenig] = np.nan

    def _grundriss(self):
        m = self.median
        ok = ~np.isnan(m)
        if ok.sum() < 10:
            self.linien, self.flaeche = [], 0.0
            return
        pts = np.stack([m[ok] * COS[ok], m[ok] * SIN[ok]], 1)
        self.linien = ransac_linien(pts)
        # sichtbare Fläche: Polygon der gemittelten Punkte in Winkelreihenfolge
        x, y = pts[:, 0] / 1000, pts[:, 1] / 1000
        self.flaeche = 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))

    def _objekte(self, dist):
        self.objekte = []
        for g in gruppen(dist):
            d = dist[g]
            x, y = d * COS[g], d * SIN[g]
            breite = float(np.hypot(x[-1] - x[0], y[-1] - y[0]))
            if max(x.max() - x.min(), y.max() - y.min()) > 1500:
                continue                       # Wandstück, kein Gegenstand
            self.objekte.append(dict(x0=float(x.min()), x1=float(x.max()), y0=float(y.min()),
                                     y1=float(y.max()), breite=breite,
                                     abstand=float(d.min()), winkel=int(g[int(np.argmin(d))])))
        ok = ~np.isnan(dist) & (dist > 120)
        if ok.any():
            a = int(np.nanargmin(np.where(ok, dist, np.nan)))
            self.naechstes = (a, float(dist[a]))
        else:
            self.naechstes = None
        # größte freie Richtung: längste Folge von Winkeln ohne Hindernis näher als 1 m
        frei = np.isnan(dist) | (dist > 1000)
        if frei.all():
            self.frei = (0, 360)
        else:
            f2 = np.concatenate([frei, frei])
            best, start, lauf = (0, 0), 0, 0
            for i, v in enumerate(f2):
                if v:
                    if lauf == 0:
                        start = i
                    lauf += 1
                    if lauf > best[1] and lauf <= 360:
                        best = (start, lauf)
                else:
                    lauf = 0
            self.frei = (best[0] % 360, best[1])

    def _bewegung(self, dist, t):
        self.bewegt = np.zeros((0, 2))
        self.person = None
        if len(self.umlaeufe) < self.HINTERGRUND_MIN:
            return
        bg, st, anteil = self.median, self.streuung, self.gueltig_anteil
        ok = ~np.isnan(dist) & (dist > 250)
        mit_bg = ~np.isnan(bg) & (np.nan_to_num(st, nan=999) < 40)
        neu = np.isnan(bg) & (anteil < 0.05)
        mov = ok & ((mit_bg & (dist < bg - self.BEWEGUNG_MM)) | neu)
        if mov.sum() < 3:
            self._person_weg()
            return
        d = np.where(mov, dist, np.nan)
        gr = [g for g in gruppen(d, max_sprung=300) if len(g) >= 4]
        if not gr:
            self._person_weg()
            return
        g = max(gr, key=len)
        self._treffer += 1
        self._fehlt = 0
        if self._treffer < 2:          # erst ab zwei Umläufen hintereinander als Person werten
            return
        x, y = d[g] * COS[g], d[g] * SIN[g]
        self.bewegt = np.stack([x, y], 1)
        cx, cy = float(x.mean()), float(y.mean())
        if self._letzte_pos is not None:
            dt = t - self._letzte_pos[2]
            if 0 < dt < 1.5:
                v = math.hypot(cx - self._letzte_pos[0], cy - self._letzte_pos[1]) / 1000 / dt
                self.geschw = 0.8 * self.geschw + 0.2 * min(v, 5.0)
        self._letzte_pos = (cx, cy, t)
        self.person = (cx, cy)
        self.spur.append((cx, cy))
        if not self._person_vorher:
            self.personen_ereignisse += 1
        self._person_vorher = True
        if self.aktiv["heatmap"]:
            self.heat.add([cx], [cy])

    def _person_weg(self):
        self._treffer = 0
        self._fehlt += 1
        if self._fehlt >= 4:           # erst nach vier leeren Umläufen gilt die Bewegung als vorbei
            self._person_vorher = False
        self._letzte_pos = None
        self.geschw *= 0.9

    def gesundheit(self, frames_ok, frames_bad, aux):
        """Kennzahlen für den Gesundheitscheck."""
        g = {}
        ruhig = ~np.isnan(self.streuung) & (self.streuung < 60)
        g["rauschen"] = float(np.median(self.streuung[ruhig])) if ruhig.sum() >= 5 else None
        if len(self.rpm) >= 10:
            r = np.array(self.rpm)
            med = float(np.median(r))
            r = r[np.abs(r - med) < 0.2 * med]          # Ausreißer im Header nicht mitzählen
            g["rpm"] = med
            g["rpm_schwank"] = float(np.std(r) / med * 100) if len(r) > 2 else None
            g["ausreisser"] = int(len(self.rpm) - len(r))
        else:
            g["rpm"] = g["rpm_schwank"] = None
            g["ausreisser"] = 0
        g["gueltig"] = float(np.mean([(~np.isnan(u)).mean() for u in self.umlaeufe]) * 100) \
            if self.umlaeufe else None
        tot = frames_ok + frames_bad
        g["pruefsumme"] = 100.0 * frames_ok / tot if tot else None
        g["aux"] = aux
        probleme = []
        if g["rauschen"] is not None and g["rauschen"] > 25:
            probleme.append("Rauschen hoch")
        if g["rpm_schwank"] is not None and g["rpm_schwank"] > 5:
            probleme.append("Drehzahl schwankt")
        if g["rpm"] is not None and not (200 < g["rpm"] < 340):
            probleme.append("Drehzahl außerhalb")
        if g["pruefsumme"] is not None and g["pruefsumme"] < 99:
            probleme.append("Prüfsummenfehler")
        if g["gueltig"] is not None and g["gueltig"] < 20:
            probleme.append("wenig gültige Punkte")
        if g["rpm"] is None:
            g["urteil"], g["stufe"] = "noch zu wenig Daten", 0
        elif probleme:
            g["urteil"], g["stufe"] = "Prüfen: " + ", ".join(probleme), 2 if len(probleme) > 1 else 1
        else:
            g["urteil"], g["stufe"] = "Sensor gesund", 0
        self.gesund = g
        return g

    def material(self):
        """Pro Winkel: Klasse 0 = kein Echo, 1 = schwach, 2 = mittel, 3 = stark; dazu Stärke 0..1."""
        im = self.int_mittel
        ok = ~np.isnan(im) & (self.gueltig_anteil > 0.2)
        staerke = np.zeros(360)
        if ok.sum() >= 5:
            p95 = max(np.percentile(im[ok], 95), 1)
            staerke[ok] = np.clip(im[ok] / p95, 0, 1)
        klasse = np.where(~ok, 0, np.where(staerke < 0.15, 1, np.where(staerke < 0.6, 2, 3)))
        return klasse, staerke
