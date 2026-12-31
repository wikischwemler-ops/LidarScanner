# LidarScanner – starting and stopping

## Check the setup
1. Lidar LDS-007 on the ESP32 carrier board: red → 5V (V pin, jumper on 5V), blue → GND, yellow → GPIO16, green → GPIO17.
2. Power the carrier board externally (best 5 V over USB-C, otherwise the DC socket).
3. Connect the ESP32 to the PC over USB (data cable). It reports as **LDS007** (last seen on COM14).

## Start
1. Double-click **`start_lidar_gui.bat`** in the LidarScanner folder
   (or in the terminal: `cd software\gui` and `python lidar_gui.py --serial`).
2. In the GUI, click **"LDS007 suchen"** (find). The right COM port is selected.
3. Click **"Verbinden"** (connect).
4. Click the green button **"▶ Start"**. The motor starts, the points appear after about 1–2 s.

## Stop
1. Click the red button **"■ Stop"**. The motor stops.
2. Click **"Trennen"** (disconnect). (If the lidar is still running, "Trennen" or closing the window stops it automatically.)
3. Close the window. After that, the external supply can be removed.

## Without hardware (demo)
`start_lidar_gui.bat demo` or `python lidar_gui.py`: the GUI shows a simulated room.

## Analyses
The **Analysen** field on the right holds seven evaluations: floor plan, occupancy map, objects, motion, heatmap, material map and health check.
All are on at the first start. The tick switches each one off or on, "alle an" and "alle aus" switch all of them. The choice is kept for the next start.
Motion detection first learns the empty room for about 15 revolutions. If the room has changed, click "neu lernen" (learn again).

## View and size
- **⤢ An Bildschirm anpassen** (fit to screen; at the top in the bar, also Ctrl 0 or a double-click in the radar) brings everything back: radar centred and fully visible, right column scrolled to the top, size 100 %, window entirely on the screen.
- You set the size of the interface at the bottom right (70 % to 160 %) or with Ctrl + and Ctrl −. The setting is saved.
- The program adapts to screen size, resolution and Windows scaling (125 %, 150 %, 200 %) by itself. If the window is narrow or upright, the radar is at the top and the figures below it.
- In the radar you can zoom with the mouse wheel and drag. It can never be pushed entirely out of the picture.

## Updates
- At the start, LidarScanner looks for a new version on GitHub. If there is one, the orange button **⬆ Update installieren** (install update) appears at the bottom right.
- **Nach Updates suchen** (check for updates) checks at once. If there is a new version, it is downloaded, verified with the checksum and the installer is started. LidarScanner closes for this and restarts at the end of the installer.

## If something does not work
| Problem | Solution |
|---|---|
| "Kein LDS007 gefunden" (none found) | Check the USB cable (data cable, directly on the laptop, not on the dock). Close other programs (Arduino IDE, terminal) on the port. |
| Motor turns briefly and stops | Supply too weak: use an external 5 V power supply. |
| No points, but bytes arrive | Click "▶ Start" again. Baud rate 115200, 8N1. |
| Port in use | First "Trennen" in the GUI, then connect again. |

Control commands to the ESP32 (type into the "Befehl" field, then "Senden"): `#ID?`, `#INFO?`, `#FWD=0`/`#FWD=1`, `#HELP`.

## The command field
To the right of Start/Stop is a free text field with "Senden" (send). You normally do not need it.
It is for test commands to the ESP32, e.g. `#ID?` (answers `#ID:LDS007`), `#INFO?` or `#PING`.
Start and Stop send `startlds$` and `stoplds$` internally. The `$` is only the end character of these lidar commands.

## Standalone program (without Python)

- Installer `LidarScanner-Setup-<version>.exe` from the GitHub release: installs without administrator rights, creates Start menu and, on request, desktop shortcuts. Uninstall through Windows Settings → Apps.
- Without installation: `LidarScanner-<version>-portable.exe` – a double-click is enough, starts directly in hardware mode.
- Updates: if there is a new version, **⬆ Update installieren** appears at the bottom right.
- Demo without hardware: `LidarScanner.exe --demo`
- Rebuild after code changes: `packaging\build_exe.bat` (installer and portable EXE under `artifacts\`)
