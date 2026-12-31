# LidarScanner – Starten und Stoppen

## Aufbau prüfen
1. Lidar LDS-007 am ESP32-Trägerboard: rot → 5V (V-Pin, Jumper auf 5V), blau → GND, gelb → GPIO16, grün → GPIO17.
2. Trägerboard extern versorgen (am besten 5 V über USB-C, sonst DC-Buchse).
3. ESP32 per USB mit dem PC verbinden (Datenkabel). Er meldet sich als **LDS007** (zuletzt COM14).

## Starten
1. Doppelklick auf **`start_lidar_gui.bat`** im Ordner LidarScanner
   (oder im Terminal: `cd software\gui` und `python lidar_gui.py --serial`).
2. In der GUI auf **„LDS007 suchen“** klicken. Der richtige COM-Port wird ausgewählt.
3. **„Verbinden“** klicken.
4. Den grünen Knopf **„▶ Start“** klicken. Der Motor läuft an, nach etwa 1–2 s erscheinen die Punkte.

## Stoppen
1. Den roten Knopf **„■ Stop“** klicken. Der Motor hält an.
2. **„Trennen“** klicken. (Läuft der Lidar noch, hält „Trennen“ oder Fenster-Schließen ihn automatisch an.)
3. Fenster schließen. Danach kann die externe Versorgung ab.

## Ohne Hardware (Demo)
`start_lidar_gui.bat demo` oder `python lidar_gui.py`: Die GUI zeigt einen simulierten Raum.

## Analysen
Rechts im Feld **Analysen** stehen sieben Auswertungen: Grundriss, Belegungskarte, Objekte, Bewegung, Heatmap, Materialkarte und Gesundheitscheck.
Alle sind beim ersten Start an. Mit dem Haken schaltest du jede einzeln ab oder an, „alle an“ und „alle aus“ schalten alle. Die Auswahl bleibt beim nächsten Start erhalten.
Die Bewegungserkennung lernt zuerst etwa 15 Umläufe lang den leeren Raum. Hat sich der Raum verändert, klick auf „neu lernen“.

## Ansicht und Größe
- **⤢ An Bildschirm anpassen** (oben in der Leiste, auch Strg 0 oder Doppelklick ins Radar) holt alles zurück: Radar mittig und ganz sichtbar, rechte Spalte nach oben gerollt, Größe 100 %, Fenster ganz auf dem Bildschirm.
- Die Größe der Oberfläche stellst du unten rechts ein (70 % bis 160 %) oder mit Strg + und Strg −. Die Einstellung bleibt gespeichert.
- Das Programm passt sich Bildschirmgröße, Auflösung und Windows-Skalierung (125 %, 150 %, 200 %) selbst an. Ist das Fenster schmal oder hochkant, steht das Radar oben und die Kennzahlen darunter.
- Im Radar kannst du mit dem Mausrad zoomen und ziehen. Es lässt sich dabei nie ganz aus dem Bild schieben.

## Updates
- Beim Start schaut LidarScanner auf GitHub nach einer neuen Version. Gibt es eine, erscheint unten rechts der orange Knopf **⬆ Update installieren**.
- **Nach Updates suchen** prüft sofort. Ist eine neue Version da, wird sie gleich geladen, mit der Prüfsumme kontrolliert und der Installer gestartet. LidarScanner schließt sich dafür und startet am Ende des Installers neu.

## Wenn etwas nicht geht
| Problem | Lösung |
|---|---|
| „Kein LDS007 gefunden“ | USB-Kabel prüfen (Datenkabel, direkt am Laptop, nicht am Dock). Anderes Programm (Arduino-IDE, Terminal) auf dem Port schließen. |
| Motor dreht kurz und bleibt stehen | Versorgung zu schwach: externes 5-V-Netzteil verwenden. |
| Keine Punkte, aber Bytes kommen | Nochmal „▶ Start“ klicken. Baudrate 115200, 8N1. |
| Port belegt | GUI zuerst „Trennen“, dann neu verbinden. |

Steuerbefehle an den ESP32 (im Feld „Befehl“ eingeben, „Senden“): `#ID?`, `#INFO?`, `#FWD=0`/`#FWD=1`, `#HELP`.

## Das Kommando-Feld
Rechts neben Start/Stop steht ein freies Textfeld mit „Senden“. Das brauchst du normal nicht.
Es ist für Prüfbefehle an den ESP32, z. B. `#ID?` (antwortet `#ID:LDS007`), `#INFO?` oder `#PING`.
Start und Stop schicken intern `startlds$` und `stoplds$`. Das `$` ist nur das Endezeichen dieser Lidar-Befehle.

## Standalone-Programm (ohne Python)

- Installer `LidarScanner-Setup-<Version>.exe` aus dem GitHub-Release: installiert ohne Administratorrechte, legt Startmenü- und auf Wunsch Desktop-Verknüpfung an. Deinstallieren über Windows-Einstellungen → Apps.
- Ohne Installation: `LidarScanner-<Version>-portable.exe` – Doppelklick genügt, startet direkt im Hardware-Modus.
- Updates: Gibt es eine neue Version, erscheint unten rechts **⬆ Update installieren**.
- Demo ohne Hardware: `LidarScanner.exe --demo`
- Neu bauen nach Code-Änderungen: `packaging\build_exe.bat` (Installer und portable EXE unter `artifacts\`)
