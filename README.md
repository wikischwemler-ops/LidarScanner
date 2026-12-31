# LidarScanner

Turns the laser scanner of an old robot vacuum (LDS-007) into a 360° scanner for the PC. An ESP32 passes the readings on over USB, the Windows program shows the room live as a radar and analyses it. Without hardware, a built-in demo device takes over.

![LidarScanner with a real sensor: radar, key figures, speed and raw data](docs/images/echt_gui.png)

![LidarScanner with the demo device](docs/images/gui_laeuft.png)

## Key points

- Radar in real time, coloured by distance or signal strength
- Seven analyses: floor plan, map, objects, motion, heatmap, material and health
- Live figures, raw data and CSV export
- Finds the right COM port and reports new versions by itself

## Install

1. Download the setup from the [latest release](https://github.com/wikischwemler-ops/LidarScanner/releases/latest) and run it, no administrator rights needed.
2. Flash the firmware to the ESP32 and connect the lidar, see the [manual (German)](docs/handbuch.md).
3. Click **LDS007 suchen** (find), **Verbinden** (connect), **Start**. Without hardware: "LidarScanner Demo" in the Start menu.

Wiring, data format and building: [manual (German)](docs/handbuch.md). Quick guide: [ANLEITUNG.md (German)](ANLEITUNG.md). License: [MIT](LICENSE).
