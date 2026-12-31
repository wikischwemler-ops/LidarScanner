"""Anzeige der Analysen: Ebenen auf dem Radar und ein Feld mit Schaltern und Ergebnissen."""
import math

import numpy as np
import pyqtgraph as pg
from PyQt5 import QtCore, QtGui, QtWidgets

from analyse import ANALYSEN, COS, SIN

ACCENT = "#28e0b0"
TEXT = "#c8d6e0"
DIM = "#6b7f8c"
WARN = "#ffb347"
ERR = "#ff5c6c"
BLUE = "#4aa8ff"

ERKLAERUNG = {
    "grundriss": "Wände aus dem gemittelten Scan (RANSAC) mit Länge in Metern",
    "karte": "Alle Treffer sammeln sich zu einer Karte des Raums",
    "objekte": "Punktgruppen als Kästen, nächstes Hindernis und freie Richtung",
    "bewegung": "Lernt den leeren Raum; was näher ist, ist Bewegung (rot) mit Spur",
    "heatmap": "Wo sich Bewegung am häufigsten aufhält",
    "material": "Ring außen: grün = starkes Echo, gelb = schwach, rot = kein Echo (Glas, Schwarz, zu weit)",
    "gesundheit": "Rauschen, Drehzahl, Gültigkeit und Prüfsummen mit Urteil",
}


def _de(x, n=2):
    return f"{x:.{n}f}".replace(".", ",")


def _lut(farben):
    pos = np.linspace(0, 1, len(farben))
    return pg.ColorMap(pos, farben).getLookupTable(0.0, 1.0, 256, alpha=True)


class AnalyseEbenen:
    """Alle Zeichen-Ebenen der Analysen auf einem pyqtgraph-Radar."""

    def __init__(self, radar, analysator):
        self.r, self.a = radar, analysator
        n, halb = analysator.karte.n, analysator.karte.halb
        # Karte (grau-blau) und Heatmap (rot-gelb) als Bilder unter den Punkten
        self.karte = pg.ImageItem()
        self.karte.setLookupTable(_lut([(0, 0, 0, 0), (40, 80, 120, 110), (120, 180, 230, 200)]))
        self.karte.setRect(QtCore.QRectF(-halb, -halb, 2 * halb, 2 * halb))
        self.karte.setZValue(-8)
        h = analysator.heat
        self.heat = pg.ImageItem()
        self.heat.setLookupTable(_lut([(0, 0, 0, 0), (255, 60, 80, 90), (255, 170, 60, 170), (255, 240, 120, 230)]))
        self.heat.setRect(QtCore.QRectF(-h.halb, -h.halb, 2 * h.halb, 2 * h.halb))
        self.heat.setZValue(-7)
        # Wände
        self.waende = pg.PlotCurveItem(pen=pg.mkPen(ACCENT, width=4), connect="pairs")
        self.waende_glow = pg.PlotCurveItem(pen=pg.mkPen(QtGui.QColor(40, 224, 176, 60), width=12),
                                            connect="pairs")
        self.wand_text = []
        # Objekte
        self.kaesten = pg.PlotCurveItem(pen=pg.mkPen(QtGui.QColor(74, 168, 255, 150), width=1.2),
                                        connect="pairs")
        self.naechst = pg.PlotCurveItem(pen=pg.mkPen(WARN, width=2, style=QtCore.Qt.DashLine))
        self.naechst_text = pg.TextItem("", color=WARN, anchor=(0, 1))
        self.frei = pg.PlotCurveItem(pen=None, brush=pg.mkBrush(40, 224, 176, 28), fillLevel=None)
        # Bewegung
        self.bewegt = pg.ScatterPlotItem(size=9, pen=None, brush=pg.mkBrush(ERR), pxMode=True)
        self.spur = pg.PlotCurveItem(pen=pg.mkPen(QtGui.QColor(255, 92, 108, 150), width=2))
        self.kasten = pg.PlotCurveItem(pen=pg.mkPen(ERR, width=2))
        self.person_text = pg.TextItem("", color=ERR, anchor=(0, 1))
        # Material-Ring
        self.ring = pg.ScatterPlotItem(size=5, pen=None, pxMode=True, symbol="s")
        for it in (self.karte, self.heat, self.frei, self.waende_glow, self.waende, self.kaesten,
                   self.naechst, self.naechst_text, self.spur, self.bewegt, self.kasten,
                   self.person_text, self.ring):
            radar.addItem(it)
        for it in (self.frei, self.waende_glow, self.waende, self.kaesten, self.naechst):
            it.setZValue(-5)

    def massstab(self, m):
        """Schriftgröße der Beschriftungen und Punktgrößen an den Maßstab anpassen."""
        self.m = m
        for t in self.wand_text + [self.naechst_text, self.person_text]:
            t.setFont(self._font())
        self.bewegt.setSize(9 * m)
        self.ring.setSize(5 * m)

    def _font(self):
        f = QtGui.QFont()
        f.setPointSizeF(9 * getattr(self, "m", 1.0))
        return f

    def _txt(self, liste, n):
        while len(liste) < n:
            t = pg.TextItem("", color=ACCENT, anchor=(0.5, 1))
            t.setFont(self._font())
            t.setZValue(5)
            self.r.addItem(t)
            liste.append(t)
        for t in liste[n:]:
            t.setText("")

    def zeichnen(self):
        a, akt = self.a, self.a.aktiv
        # Karte / Heatmap
        if akt["karte"] and a.karte.feld.max() > 0:
            f = a.karte.feld
            self.karte.setImage(np.clip(f / max(np.percentile(f[f > 0], 90), 1e-6), 0, 1),
                                autoLevels=False, levels=(0, 1))
            halb = a.karte.halb
            self.karte.setRect(QtCore.QRectF(-halb, -halb, 2 * halb, 2 * halb))
            self.karte.show()
        else:
            self.karte.hide()
        if akt["heatmap"] and a.heat.feld.max() > 0:
            f = a.heat.feld
            img = f.copy()
            # weich zeichnen (3×3)
            img = (img + np.roll(img, 1, 0) + np.roll(img, -1, 0) + np.roll(img, 1, 1) + np.roll(img, -1, 1)) / 5
            self.heat.setImage(np.sqrt(img / img.max()), autoLevels=False, levels=(0, 1))
            halb = a.heat.halb
            self.heat.setRect(QtCore.QRectF(-halb, -halb, 2 * halb, 2 * halb))
            self.heat.show()
        else:
            self.heat.hide()
        # Grundriss
        if akt["grundriss"] and a.linien:
            xs, ys = [], []
            for l in a.linien:
                xs += [l["p1"][0], l["p2"][0]]
                ys += [l["p1"][1], l["p2"][1]]
            self.waende.setData(xs, ys)
            self.waende_glow.setData(xs, ys)
            self._txt(self.wand_text, len(a.linien))
            for t, l in zip(self.wand_text, a.linien):
                m = (l["p1"] + l["p2"]) / 2
                t.setText(f"{_de(l['laenge'] / 1000)} m")
                t.setPos(m[0], m[1])
        else:
            self.waende.setData([], [])
            self.waende_glow.setData([], [])
            self._txt(self.wand_text, 0)
        # Objekte
        if akt["objekte"]:
            xs, ys = [], []
            for o in a.objekte:
                if max(o["x1"] - o["x0"], o["y1"] - o["y0"]) > 1500:
                    continue           # Wände nicht einrahmen, nur Gegenstände
                x0, x1, y0, y1 = o["x0"] - 40, o["x1"] + 40, o["y0"] - 40, o["y1"] + 40
                for p, q in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
                    xs += [p[0], q[0]]
                    ys += [p[1], q[1]]
            self.kaesten.setData(xs, ys)
            if a.naechstes:
                w, d = a.naechstes
                x, y = d * COS[w], d * SIN[w]
                self.naechst.setData([0, x], [0, y])
                self.naechst_text.setText(f"nächstes {_de(d / 1000)} m")
                self.naechst_text.setPos(x, y)
            else:
                self.naechst.setData([], [])
                self.naechst_text.setText("")
            if a.frei and a.frei[1] >= 10:
                s, n = a.frei
                r = min(1000, self.r.max_r)
                w = np.radians(np.arange(s, s + n + 1))
                self.frei.setData(np.r_[0, r * np.cos(w), 0], np.r_[0, r * np.sin(w), 0])
            else:
                self.frei.setData([], [])
        else:
            self.kaesten.setData([], [])
            self.naechst.setData([], [])
            self.naechst_text.setText("")
            self.frei.setData([], [])
        # Bewegung
        if akt["bewegung"] and a.person is not None:
            self.bewegt.setData(a.bewegt[:, 0], a.bewegt[:, 1])
            sp = np.array(a.spur)
            self.spur.setData(sp[:, 0], sp[:, 1])
            cx, cy = a.person
            g = 300
            self.kasten.setData([cx - g, cx + g, cx + g, cx - g, cx - g], [cy - g, cy - g, cy + g, cy + g, cy - g])
            self.person_text.setText(f"Bewegung  {_de(a.geschw)} m/s · {_de(math.hypot(cx, cy) / 1000)} m")
            self.person_text.setPos(cx + g, cy + g)
        else:
            self.bewegt.setData([], [])
            if not akt["bewegung"]:
                self.spur.setData([], [])
            self.kasten.setData([], [])
            self.person_text.setText("")
        # Material
        if akt["material"]:
            klasse, staerke = a.material()
            r = self.r.max_r * 1.02
            farben = {0: (255, 92, 108, 200), 1: (255, 200, 80, 220), 2: (120, 220, 160, 220), 3: (40, 255, 170, 255)}
            br = [pg.mkBrush(*farben[int(k)]) for k in klasse]
            self.ring.setData(r * COS, r * SIN, brush=br)
        else:
            self.ring.setData([], [])


class AnalyseFeld(QtWidgets.QFrame):
    """Schalter für jede Analyse (Standard an, wird gemerkt) und die Ergebnisse als Text."""

    umgeschaltet = QtCore.pyqtSignal()

    def __init__(self, analysator, einstellungen):
        super().__init__()
        self.setObjectName("panel")
        self.a, self.ein = analysator, einstellungen
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 10)
        kopf = QtWidgets.QHBoxLayout()
        h = QtWidgets.QLabel("ANALYSEN")
        h.setObjectName("h")
        kopf.addWidget(h)
        kopf.addStretch()
        alle = QtWidgets.QPushButton("alle an")
        keine = QtWidgets.QPushButton("alle aus")
        neu = QtWidgets.QPushButton("neu lernen")
        neu.setToolTip("Hintergrund, Karte und Heatmap verwerfen und neu aufbauen")
        for b in (alle, keine, neu):
            b.setStyleSheet("padding: 2px 8px;")
            kopf.addWidget(b)
        lay.addLayout(kopf)
        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(4)
        self.chk, self.res = {}, {}
        for i, (k, name) in enumerate(ANALYSEN):
            c = QtWidgets.QCheckBox(name)
            an = str(self.ein.value(f"analyse/{k}", "true")).lower() in ("true", "1")
            c.setChecked(an)
            self.a.aktiv[k] = an
            c.setToolTip(ERKLAERUNG[k])
            c.toggled.connect(lambda v, k=k: self._schalten(k, v))
            r = QtWidgets.QLabel("–")
            r.setStyleSheet(f"color: {DIM};")
            r.setWordWrap(True)
            r.setToolTip(ERKLAERUNG[k])
            grid.addWidget(c, i, 0)
            grid.addWidget(r, i, 1)
            self.chk[k], self.res[k] = c, r
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)
        alle.clicked.connect(lambda: [c.setChecked(True) for c in self.chk.values()])
        keine.clicked.connect(lambda: [c.setChecked(False) for c in self.chk.values()])
        neu.clicked.connect(self.a.reset)

    def _schalten(self, k, v):
        self.a.aktiv[k] = v
        self.ein.setValue(f"analyse/{k}", v)
        if k == "karte" and not v:
            self.a.karte.leeren()
        if k == "heatmap" and not v:
            self.a.heat.leeren()
        if k == "bewegung" and not v:
            self.a.spur.clear()
        self.umgeschaltet.emit()

    def _set(self, k, text, farbe=None):
        r = self.res[k]
        if not self.a.aktiv[k]:
            text, farbe = "aus", DIM
        r.setText(text)
        r.setStyleSheet(f"color: {farbe or TEXT};")

    def aktualisieren(self, frames_ok, frames_bad, aux):
        a = self.a
        n = len(a.umlaeufe)
        if a.linien:
            l = a.linien[0]
            self._set("grundriss", f"{len(a.linien)} Wände · längste {_de(l['laenge'] / 1000)} m, "
                                   f"Abstand {_de(l['abstand'] / 1000)} m, eben ±{_de(l['rms'], 0)} mm · "
                                   f"sichtbar ≈ {_de(a.flaeche, 1)} m²")
        else:
            self._set("grundriss", "sammle Umläufe …" if n < 5 else "keine Wand erkannt", DIM)
        belegt = int((a.karte.feld > 0.5).sum())
        self._set("karte", f"{belegt} Zellen belegt (5 cm Raster)" if belegt else "noch leer", None if belegt else DIM)
        if a.naechstes:
            frei = f", freie Richtung {(a.frei[0] + a.frei[1] // 2) % 360}° ({a.frei[1]}° breit)" if a.frei and a.frei[1] else ""
            self._set("objekte", f"{len(a.objekte)} Objekte · nächstes {_de(a.naechstes[1] / 1000)} m bei "
                                 f"{a.naechstes[0]}°{frei}")
        else:
            self._set("objekte", "keine Punkte", DIM)
        if n < a.HINTERGRUND_MIN:
            self._set("bewegung", f"lerne Hintergrund … {n}/{a.HINTERGRUND_MIN}", DIM)
        elif a.person is not None:
            self._set("bewegung", f"BEWEGUNG {_de(a.geschw)} m/s bei {_de(math.hypot(*a.person) / 1000)} m · "
                                  f"Ereignisse {a.personen_ereignisse}", ERR)
        else:
            self._set("bewegung", f"ruhig · Ereignisse {a.personen_ereignisse}", ACCENT)
        hz = a.heat.feld.sum()
        self._set("heatmap", f"{int(hz)} Positionen gesammelt" if hz else "noch keine Bewegung", None if hz else DIM)
        klasse, _ = a.material()
        c = np.bincount(klasse, minlength=4)
        self._set("material", f"kein Echo {c[0]}° · schwach {c[1]}° · mittel {c[2]}° · stark {c[3]}°")
        g = a.gesundheit(frames_ok, frames_bad, aux)
        if g["rpm"] is None:
            self._set("gesundheit", g["urteil"], DIM)
        else:
            teile = [g["urteil"]]
            if g["rauschen"] is not None:
                teile.append(f"Rauschen {_de(g['rauschen'], 1)} mm")
            teile.append(f"{_de(g['rpm'], 0)} U/min ±{_de(g['rpm_schwank'] or 0, 1)} %")
            if g["pruefsumme"] is not None:
                teile.append(f"Prüfsumme {_de(g['pruefsumme'], 2)} %")
            if g["gueltig"] is not None:
                teile.append(f"gültig {_de(g['gueltig'], 0)} %")
            self._set("gesundheit", " · ".join(teile), (ACCENT, WARN, ERR)[g["stufe"]])
