# LidarScanner

Macht aus dem Laserscanner eines alten Saugroboters (LDS-007) einen 360°-Scanner für den PC. Ein ESP32 reicht die Messwerte per USB weiter, das Windows-Programm zeigt den Raum live als Radar und wertet ihn aus. Ohne Hardware läuft ein eingebautes Demo-Gerät.

![LidarScanner mit echtem Sensor: Radar, Kennzahlen, Drehzahl und Rohdaten](docs/images/echt_gui.png)

![LidarScanner mit dem Demo-Gerät](docs/images/gui_laeuft.png)

## Kurz gesagt

- Radar in Echtzeit, Farbe nach Entfernung oder Signalstärke
- Sieben Analysen: Grundriss, Karte, Objekte, Bewegung, Heatmap, Material, Gesundheit
- Live-Kennzahlen, Rohdaten und Export als CSV
- Sucht den richtigen COM-Port und meldet neue Versionen selbst

## Installation

1. Setup aus dem [neuesten Release](https://github.com/wikischwemler-ops/LidarScanner/releases/latest) laden und starten, ohne Administratorrechte.
2. Firmware auf den ESP32 laden und den Lidar anschließen, siehe [Handbuch](docs/handbuch.md).
3. **LDS007 suchen**, **Verbinden**, **Start**. Ohne Hardware: „LidarScanner Demo“ im Startmenü.

Beschaltung, Datenformat und Bauen: [Handbuch](docs/handbuch.md). Kurzanleitung: [ANLEITUNG.md](ANLEITUNG.md). Lizenz: [MIT](LICENSE).
