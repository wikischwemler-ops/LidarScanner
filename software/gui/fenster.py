"""Fenstergröße: Das Fenster liegt immer ganz auf dem Bildschirm, der Inhalt wächst und schrumpft mit.

Die Berechnung (massstab, start, hinein) kommt ohne Qt aus. Rechtecke sind (x, y, breite, hoehe) in
Bildschirmpunkten, "frei" ist der Bildschirm ohne Taskleiste, "skala" die Windows-Skalierung (1.5 = 150 %).
"""
import re
import sys

from PyQt5 import QtCore, QtWidgets

ANTEIL = 0.94                # so viel der freien Fläche belegt das Fenster höchstens: rundum bleibt ein Rand
KLEINSTER, GROESSTER = 0.75, 1.4


def massstab(frei, skala, entwurf):
    """Maßstab des Inhalts im Verhältnis zum Bildschirm, begrenzt, damit Text lesbar bleibt."""
    m = min(frei[2] / skala / entwurf[0], frei[3] / skala / entwurf[1]) * ANTEIL
    if m > 1:                # große Bildschirme sollen auch mehr zeigen, nicht nur größere Schrift
        m = 1 + (m - 1) / 2
    return round(max(KLEINSTER, min(GROESSTER, m)), 2)


def start(frei, skala, entwurf):
    """Startrechteck samt Rahmen: mittig, mit Rand auf allen Seiten."""
    m = massstab(frei, skala, entwurf) * skala
    b, h = int(min(entwurf[0] * m, frei[2] * ANTEIL)), int(min(entwurf[1] * m, frei[3] * ANTEIL))
    return frei[0] + (frei[2] - b) // 2, frei[1] + (frei[3] - h) // 2, b, h


def hinein(fenster, frei):
    """Verkleinert und verschiebt ein Fenster nur so weit, dass es ganz in der freien Fläche liegt."""
    b, h = min(fenster[2], frei[2]), min(fenster[3], frei[3])
    return (max(frei[0], min(fenster[0], frei[0] + frei[2] - b)),
            max(frei[1], min(fenster[1], frei[1] + frei[3] - h)), b, h)


def stil(css, m):
    """Schriftgrößen (pt) eines Stylesheets mit dem Maßstab multiplizieren."""
    return re.sub(r"(\d+(?:\.\d+)?)pt", lambda t: f"{float(t.group(1)) * m:.2f}pt", css)


class Umbruch(QtWidgets.QLayout):
    """Leiste, die in die nächste Zeile umbricht, wenn das Fenster schmaler ist."""

    def __init__(self, abstand=6):
        super().__init__()
        self._teile = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(abstand)

    def addItem(self, teil):
        self._teile.append(teil)

    def count(self):
        return len(self._teile)

    def itemAt(self, i):
        return self._teile[i] if 0 <= i < len(self._teile) else None

    def takeAt(self, i):
        return self._teile.pop(i) if 0 <= i < len(self._teile) else None

    def expandingDirections(self):
        return QtCore.Qt.Orientations()

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, breite):
        return self._legen(QtCore.QRect(0, 0, breite, 0), False)

    def setGeometry(self, r):
        super().setGeometry(r)
        self._legen(r, True)

    def minimumSize(self):
        g = QtCore.QSize()
        for t in self._teile:
            g = g.expandedTo(t.minimumSize())
        return g

    sizeHint = minimumSize

    def _legen(self, r, setzen):
        zeilen, x = [[]], 0
        for t in self._teile:
            b = t.sizeHint().width()
            if x and x + b > r.width():
                zeilen.append([])
                x = 0
            zeilen[-1].append((t, x, b))
            x += b + self.spacing()
        y = r.y()
        for zeile in zeilen:
            h = max((t.sizeHint().height() for t, _, _ in zeile), default=0)
            if setzen:
                for t, x, b in zeile:
                    t.setGeometry(QtCore.QRect(r.x() + x, y, b, h))
            y += h + self.spacing()
        return y - self.spacing() - r.y()


class Rollspalte(QtWidgets.QScrollArea):
    """Senkrecht rollbar; in der Breite bleibt mindestens so viel Platz, wie der Inhalt braucht."""

    def __init__(self, inhalt):
        super().__init__()
        self.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setWidgetResizable(True)
        self.setWidget(inhalt)

    def minimumSizeHint(self):
        rollbalken = self.verticalScrollBar().sizeHint().width()
        return QtCore.QSize(self.widget().minimumSizeHint().width() + rollbalken, 100)


class Bildschirmpassung(QtCore.QObject):
    """Setzt Größe, Lage und Maßstab beim Start und nach jedem Wechsel von Bildschirm, Auflösung oder Skalierung.

    zoomen(m) stellt den Inhalt auf den Maßstab m um.
    """

    def __init__(self, fenster, entwurf, zoomen):
        super().__init__(fenster)
        self.fenster, self.entwurf, self.zoomen = fenster, entwurf, zoomen
        self.m = None
        self._warten = QtCore.QTimer(self, singleShot=True, interval=250)
        self._warten.timeout.connect(self._passen)
        app = QtWidgets.QApplication.instance()
        for signal in (app.screenAdded, app.screenRemoved, app.primaryScreenChanged):
            signal.connect(self._neue_schirme)
        self._bekannt = set()
        self._neue_schirme()
        schirm = app.primaryScreen()
        self._zoom(schirm)
        x, y, b, h = start(self._frei(schirm), self._skala(schirm), entwurf)
        # setGeometry meint die Fläche ohne Titelleiste und Rahmen
        rand, titel = round(8 * self._skala(schirm)), round(31 * self._skala(schirm))
        fenster.setGeometry(x + rand, y + titel, b - 2 * rand, h - titel - rand)

    @staticmethod
    def _frei(schirm):
        r = schirm.availableGeometry()
        return r.x(), r.y(), r.width(), r.height()

    @staticmethod
    def _skala(schirm):
        return schirm.logicalDotsPerInch() / 96

    def _neue_schirme(self, *_):
        for s in QtWidgets.QApplication.screens():
            if s not in self._bekannt:
                self._bekannt.add(s)
                s.availableGeometryChanged.connect(self.spaeter)
                s.logicalDotsPerInchChanged.connect(self.spaeter)
                s.destroyed.connect(lambda _=None, s=s: self._bekannt.discard(s))
        self.spaeter()

    def spaeter(self, *_):
        """Windows meldet mehrere Änderungen kurz hintereinander: erst danach eingreifen."""
        self._warten.start()

    def _zoom(self, schirm):
        m = massstab(self._frei(schirm), self._skala(schirm), self.entwurf)
        if m != self.m:
            self.m = m
            self.zoomen(m)

    def _passen(self):
        f = self.fenster
        if not f.isVisible() or f.isMinimized():
            return
        if _maustaste():     # wird noch mit der Maus gezogen
            self.spaeter()
            return
        r = f.frameGeometry()
        schirm = QtWidgets.QApplication.screenAt(r.center()) or QtWidgets.QApplication.primaryScreen()
        self._zoom(schirm)
        if f.isMaximized() or f.isFullScreen():
            return
        ist = r.x(), r.y(), r.width(), r.height()
        soll = hinein(ist, self._frei(schirm))
        if soll != ist:
            f.resize(f.width() + soll[2] - ist[2], f.height() + soll[3] - ist[3])
            f.move(soll[0], soll[1])


def _maustaste():
    if sys.platform != "win32":
        return False
    import ctypes
    return bool(ctypes.windll.user32.GetAsyncKeyState(1) & 0x8000)
