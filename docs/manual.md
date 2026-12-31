Full manual. Short version: [README.md](../README.md)

<p align="center">
  <img src="images/banner.png" alt="LidarScanner – a robot vacuum lidar sees your room, live on the PC" width="100%">
</p>

<p align="center">
  <a href="https://github.com/wikischwemler-ops/LidarScanner/releases/latest"><img src="https://img.shields.io/github/v/release/wikischwemler-ops/LidarScanner?label=Download&color=28e0b0&style=for-the-badge" alt="Download"></a>
  <img src="https://img.shields.io/badge/Windows-EXE_without_Python-0b1016?style=for-the-badge&logo=windows&logoColor=28e0b0" alt="Windows">
  <img src="https://img.shields.io/badge/ESP32-Firmware-0b1016?style=for-the-badge&logo=espressif&logoColor=ff6a4a" alt="ESP32">
  <img src="https://img.shields.io/badge/Python-PyQt5_·_pyqtgraph-0b1016?style=for-the-badge&logo=python&logoColor=ffcc60" alt="Python">
  <a href="../LICENSE"><img src="https://img.shields.io/badge/License-MIT-0b1016?style=for-the-badge&labelColor=28e0b0&color=0b1016" alt="License MIT"></a>
</p>

<p align="center"><b>A retired robot vacuum becomes a 360° laser scanner.</b><br>
The LDS-007 turns a good 4 times per second and measures around 1000 points per second – and your room appears on the screen as a glowing radar.</p>


---

## 📡 Live on the real sensor

<p align="center">
  <img src="images/echt_gui.gif" alt="The whole interface with a real lidar" width="100%"><br>
  <sub>Recording with real hardware: ~4.9 revolutions per second, around 1800 points per second, with speed history and hex data stream running live.</sub>
</p>

## ✨ What you see

<p align="center">
  <img src="images/gui_animation.gif" alt="The whole interface in motion" width="100%"><br>
  <sub>Built-in demo device (<code>--demo</code>): simulated room with a column, a glass front, a cabinet and a person walking in circles.</sub>
</p>

| | |
|---|---|
| 🟢 **Real-time radar** | Scan beam with an afterglow fan, every point lights up and fades with age |
| 🎨 **Two colour modes** | by distance (near = warm, far = green) or by signal strength |
| ❌ **Honest data** | red ✕ = invalid (e.g. glass), orange ring = weak signal (e.g. a dark cabinet) |
| 📈 **12 live figures** | speed, scan frequency, points/s, validity, checksum errors, data rate … |
| 🔬 **Down to the byte** | every 22-byte frame decoded, plus the raw hex stream |
| ▶ **One click** | "LDS007 suchen" (find) picks the right COM port, ▶ Start / ■ Stop control the motor |
| ⬆ **Updates** | checks GitHub at start, "Nach Updates suchen" (check for updates) downloads, verifies (SHA-256) and installs automatically |
| 🖥️ **Fits every screen** | 13 to 27 inches, Windows scaling, zoom 70–160 %, button "An Bildschirm anpassen" (fit to screen) |
| 🧠 **7 analyses** | floor plan, map, objects, motion, heatmap, material, health – each can be switched |
| 💾 **Export** | scan as CSV with angle, distance, intensity and flags |
| 🧪 **Demo without hardware** | `LidarScanner.exe --demo` simulates a room with a column, a glass front, a cabinet and a walking person |


## 🧠 Analyses from the raw data

Seven analyses run live. All are on from the start and can be switched off and on one by one in the **Analysen** field. The program remembers the choice.

| Analysis | What it shows |
|---|---|
| 📐 **Floor plan and room size** | walls by RANSAC from the averaged scan, length in metres, distance, flatness, visible area |
| 🗺️ **Occupancy map** | all hits add up to a map of the room |
| 📦 **Objects and free space** | objects framed, nearest obstacle, widest free direction |
| 🚶 **Motion / person** | learns the empty room, anything closer = motion, with track and speed |
| 🔥 **Presence heatmap** | where motion happens most often |
| 🪞 **Material map** | outer ring: strong / weak / no echo (glass, black, too far) |
| ❤️ **Health check** | noise, speed stability, validity, checksums and a verdict |


An animated preview of all analyses on the real recording: [docs/analyse/analyse_vorschau.html](analyse/analyse_vorschau.html)

## 🧭 How it works

<p align="center"><img src="images/systembild.png" alt="System overview" width="100%"></p>

```mermaid
sequenceDiagram
    participant G as LidarScanner.exe
    participant E as ESP32 "LDS007"
    participant L as LDS-007
    G->>E: #35;ID?
    E-->>G: #35;ID:LDS007 (right COM port found)
    G->>E: startlds$
    E->>L: startlds$
    Note over L: Motor spins up (about 2 s)
    loop about 270 frames per second
        L-->>E: 0xFA, index, speed, 4 x (distance, intensity), checksum
        E-->>G: passed through 1:1
    end
    G->>E: stoplds$
    E->>L: stoplds$
```

Every frame carries **4 points over 4°** – 90 frames make one full revolution.

## 🔌 Wiring

<p align="center"><img src="images/beschaltung_esp32.png" alt="Wiring of the ESP32 carrier board and the LDS-007" width="100%"></p>

| Lidar wire | Function | ESP32 carrier board |
|---|---|---|
| 🔴 red | VCC 5 V | V pin (jumper on 5 V) |
| 🔵 blue | GND | GND |
| 🟡 yellow | TX (data out) | GPIO16 (RX2) |
| 🟢 green | RX (commands in) | GPIO17 (TX2) |

External supply over USB-C 5 V or the DC socket (ESP32 + lidar ≈ 0.5 A) – on PC USB alone the motor turns briefly and stops.

## 🚀 Up and running in 60 seconds

1. **[Download the LidarScanner setup](https://github.com/wikischwemler-ops/LidarScanner/releases/latest)** and install it – without Python and without administrator rights. The installer shows how it works in a small animation. Without installation: the portable EXE from the same release.
2. Load the firmware [`esp32_lidar_bridge.ino`](../software/firmware/esp32_lidar_bridge/esp32_lidar_bridge.ino) onto the ESP32 with the Arduino IDE (board "ESP32 Dev Module").
3. Connect the lidar as above, power the carrier board externally, connect the ESP32 to the PC over USB.
4. Start the EXE → **LDS007 suchen** (find) → **Verbinden** (connect) → **▶ Start**. After 1–2 s your room appears.

No hardware at hand? Start menu → **LidarScanner Demo** (or `LidarScanner.exe --demo`).

LidarScanner reports new versions itself: **⬆ Update installieren** (install update) appears at the bottom right, one click downloads the new installer and starts it.

All pictures on one page: **LidarScanner_Uebersicht.html** in the [release](https://github.com/wikischwemler-ops/LidarScanner/releases/latest) · Quick guide: [ANLEITUNG.md](../ANLEITUNG.md)

## 🛠️ Build it yourself

Mechanics: [concept for a 3D-printed carrier](../hardware/mechanik/konzept_traeger.html) – the STL follows once the measurements are taken.

<details>
<summary><b>Run from source</b></summary>

```bash
cd software/gui
pip install -r requirements.txt
python lidar_gui.py            # demo device
python lidar_gui.py --serial   # real lidar
```

Build the installer and portable EXE: `tools\build_installer.ps1` (needs Inno Setup 6) · Record screenshots and animations again: `python packaging/capture_media.py` · Diagrams: `python packaging/svg_to_png.py`
</details>

<details>
<summary><b>Data format (22-byte frame)</b></summary>

| Byte | Content |
|---|---|
| 0 | Start `0xFA` |
| 1 | Index `0xA0..0xF9` → angle = (index − 0xA0) · 4° |
| 2–3 | Raw speed value, ÷ 112.7 = rpm (measured on the LDS-007) |
| 4–19 | 4 × distance (mm, bit 15 invalid, bit 14 weak) + intensity |
| 20–21 | 16-bit checksum |

More in [software/README.md](../software/README.md) and the [research notes](recherche.md) (German).
</details>

<details>
<summary><b>Project structure</b></summary>

```
hardware/   Wiring, circuit diagram (SVG/PNG), mechanics (concept for a 3D-printed carrier)
software/
  gui/      Python GUI (radar, speed, raw data), parser, demo device
  firmware/ ESP32 bridge "LDS007" (Arduino)
packaging/  Installer (Inno Setup), creates graphics, screenshots/animations and diagrams
tools/      Build script, Git hook setup
docs/       Overview (HTML), system picture, banner, research, pictures, recordings
```
</details>

## License

[MIT](../LICENSE) – code, firmware, drawings and 3D models may be freely used, changed and rebuilt as long as the license notice is kept.

## Branch names

New branches have exactly two levels, `<prefix>/<name>`, in lower case, e.g. `feat/radar-zoom` or `fix/stop-knopf`. Checked by the local hook `.githooks/pre-push`; set it up with `tools\git_hooks_einrichten.bat` (sets `git config core.hooksPath .githooks`).
