# MV Medienregie Merlin / Companion Netzwerk 0.3.3

Native SwiftUI-App für macOS 13 oder neuer, Apple Silicon. Die bestehende
Companion-Netzwerk-App wird erweitert, App-Name und Bundle-ID bleiben gleich.
Die Linux-App für Frodo/KJNRW bleibt unverändert bei 0.1.5.2.

## Bauen und installieren

Voraussetzungen: Apple Command Line Tools (`xcode-select --install`).
Im Repository auf Branch `feature/merlin-startcheck-issue-3`:

```bash
cd macos/CompanionNetzwerk
swift test
bash build.command --build-only
codesign --verify --strict "build/Companion Netzwerk.app"
```

`build/Companion Netzwerk.app` startet im Finder ohne Terminal und lässt sich ins
Dock ziehen. Der Build ist für die Architektur des bauenden Macs, mindestens
macOS 13, lokal Ad-hoc-signiert, weder Developer-ID-signiert noch notarisiert.
Bei einem synchronisierten Buildordner können Finder-Metadaten die Signatur
beeinträchtigen. Dann außerhalb bauen:

```bash
COMPANION_BUILD_DIR=/tmp/companion-netzwerk-build bash build.command --build-only
codesign --verify --strict "/tmp/companion-netzwerk-build/Companion Netzwerk.app"
```

Zur bewussten Installation die bisherige App schließen und im Finder sichern.
`bash build.command` baut, installiert unter `~/Applications/Companion Netzwerk.app`
und startet die App. `--build-only` installiert/startet nichts. Keine zweite
Instanz parallel zur alten App betreiben. Eintrag unter Programme des Benutzers,
Dock-/Spotlight-Start und Signatur nach Installation vor Ort kontrollieren.
Rollback: gesicherte App zurückkopieren oder vorherigen Commit bauen. Vorher
`~/Library/Application Support/CompanionNetzwerk/merlin.json` sichern. Die alte
0.2.0-App ignoriert diesen neuen Speicher; die QR-Einstellungen bleiben kompatibel.

Die installierte Versionsnummer steht direkt neben dem App-Titel im Kopfbereich.
Sie wird aus den Bundle-Metadaten gelesen.

## Vier Arbeitsbereiche

- **MV-Checkliste:** 24 einzeln abhakbare Funktionstests in sechs Kategorien,
  Fortschritt, Veranstaltungsname, Zeitstempel und lokale Persistenz.
  „Neue MV vorbereiten“ fragt nach, setzt Bestätigungen zurück und behält Profil,
  Plan, optionale Geräte und angepasste Anweisungen. Vorherige Ergebnisse vorher
  kopieren/exportieren; es gibt kein automatisches Durchlaufarchiv.
- **Merlin-Startcheck:** lesende Geräte-/App-/Netzwerkdiagnose, alle 30 Sekunden
  oder per „Jetzt prüfen“. App-Öffnen ist immer eine ausdrückliche Aktion.
- **Netzwerk & iPad:** bestehende URL-/QR-Funktion, Tablet oder Emulator,
  bevorzugte Schnittstelle gespeichert; beim ersten Start WLAN vor ATEM-LAN.
- **Übersichtsplan:** Vorschau, bearbeitbares/importierbares/exportierbares JSON
  und PDF mit Signalplan plus Material-/Softwareliste. Über die sichtbare
  Seitenauswahl zwischen **Seite 1 · Übersichtsplan** und **Seite 2 · Geräte und
  Kabelliste** wechseln. Der PDF-Export enthält immer sämtliche Seiten.
  Standardplan zwei Seiten;
  zusätzliche Materialien werden auf weitere Seiten umgebrochen.

Technische Ergebnisse ersetzen nie die manuell abzuhakenden Funktionstests.
„Bereit für MV“ erfordert sämtliche Pflichtbestätigungen und aktuelle, geklärte
Pflichtdiagnosen. Fehlende Ergebnisse/technische Fehler blockieren, auch wenn ein
früheres Häkchen erhalten bleibt. Nicht technisch prüfbare Zustände müssen
manuell bestätigt werden. Nicht verwendetes Zubehör kann pro Punkt explizit
optional markiert werden; die Endkontrolle bleibt immer Pflicht. Fehler der
nicht gewählten Mikrofonvariante blockieren den Fallback nicht.

## Checkliste direkt als PDF

**MV-Checkliste → Export → PDF mit aktuellen Checks …** öffnet die Dateiauswahl.
Nach Wahl des Speicherorts liest die App die technischen Zustände erneut und
exportiert eine lokale, ausfüllbare PDF. Bestehende manuelle Häkchen,
Bestätigungszeiten, Veranstaltungsname, optionale Punkte und eigene Anweisungen
werden übernommen. Die PDF enthält alle manuellen Funktionstests, technische
Statuswerte mit Prüfzeitpunkt und ausfüllbare Bemerkungsfelder.

Die Prüfung bleibt lesend. Prozess-/Portstatus ersetzt keine Teams-, OBS-,
Audio- oder Companion-Funktionsprüfung. Während einer laufenden Prüfung ist
kein zweiter PDF-Export möglich. Ändert sich Profil, Port oder Durchlauf während
der Prüfung, wird kein veralteter Stand gespeichert; Export erneut starten.
Lange Anweisungen erzeugen zusätzliche Seiten. Speichern erfolgt atomar.

PDF-Kästchen sind direkt anklickbar und druckbar. Der Export übernimmt den
App-Stand als Momentaufnahme; nachträgliche PDF-Eingaben synchronisieren weder
App-Häkchen noch technische Statuswerte. Dafür erneut aus der App exportieren.
Keine Python-Installation oder Cloud-Verbindung erforderlich: native PDFKit-Ausgabe.

## Profil und Datenschutz

Im Startcheck exakte Namen für BlackHole-Ausgabe, JBL-Bluetooth-Gerät und
USB-Funkmikrofoneingang hinterlegen. Erkannte Eingänge werden angezeigt; ein
USB-Empfängername wird nicht geraten. ATEM-Adresse (Vorgabe aus dem Aufbau:
192.168.10.20, vor Ort prüfen), MuteDeck-Host/-Port und App-Pfade sind editierbar.
Die Mikrofonvariante ist **Listener** als erprobter Fallback oder **MuteDeck**
als bevorzugt zu erprobender Weg. Der Profilwechsel verändert keine Companion-Tasten.

Neue Daten: `~/Library/Application Support/CompanionNetzwerk/merlin.json`
(Profil, aktueller Durchlauf, bearbeitbarer Plan; atomar geschrieben, Modus 0600).
Bei beschädigtem Speicher bleibt die Datei unverändert; App meldet den Fehler
und gibt keine Bereitschaft frei. Datei sichern/reparieren, dann App neu starten.
Speicherfehler bedeuten: Änderungen sind bis zur Fehlerbehebung nur im RAM.

Bestehende QR-Einstellungen bleiben in UserDefaults der Bundle-ID
`de.kanujugend.companion-netzwerk`: `companionPort`, `companionPath`,
`companionMode`, `companionEmulatorAddress`, neu `companionPreferredInterface`.
Keine Zugangsdaten/Token in URLs oder Plan einfügen. Kein Cloud-Dienst,
keine Audioaufnahme, kein Lesen von Kontodaten oder WLAN-Passwörtern.
Die App kann für Bluetooth/lokales Netzwerk Systemfreigaben benötigen;
verweigerte/nicht abfragbare Zustände bleiben manuell zu kontrollieren.
Ein nicht sichtbarer SSID-Name beeinträchtigt die IPv4-/QR-Funktion nicht.
Bedienungshilfen für Listener/MuteDeck werden separat in macOS eingerichtet;
diese App fordert keine Automation von Teams, OBS oder LadioCast an.

## Geordneter Aufbau und Funktionstest

1. Kameras 1/2 und Frodo per HDMI an ATEM anschließen; Netzteile/Adapter prüfen.
   HDMI-Nummern vor Ort bestätigen. Funkmikrofon-Empfänger per USB direkt an Merlin.
2. Merlin per Ethernet/USB-LAN mit ATEM verbinden; Merlin und iPad ins vorhandene
   erreichbare WLAN bringen. Kein zusätzlicher 5G-Router.
3. HDMI-Beamer an Merlin; JBL einschalten, laden und Bluetooth verbinden.
4. BlackHole 2ch verfügbar machen. LadioCast: Eingang 1 BlackHole 2ch, Routing
   **Haupt** aktiv, Hauptausgang **JBL Charge 6**. Hörbaren leisen Test durchführen.
5. OBS: ATEM per USB als Videoquelle, Szenen/Grafiken prüfen. Programm-
   Vollbildprojektor auf dem HDMI-Beamer kontrollieren, Virtual Camera starten.
6. Teams: Kamera **OBS Virtual Camera**, Lautsprecher **BlackHole 2ch**,
   Mikrofon **USB-Funkmikrofon-Empfänger**. Vorschau und Sprachtest/Testteilnehmer.
7. Companion: ATEM-Connection grün. Genau eine Mikrofonvariante verwenden.
   Listener: App läuft, Connection grün, `macOS - Key Press Process`, Taste M,
   Cmd+Shift, Prozess `Microsoft Teams`. Tasten 1/3/1 und 1/3/2 prüfen.
   MuteDeck: Teams erkannt, passende Sprache/Berechtigungen, Companion-Modul
   verbunden und Live-Feedback testen, auch bei manueller Änderung in Teams.
8. Saal-Ton AN/AUS sowie lauter/leiser **nur über LadioCast** testen. Saal AUS +
   Teams-Mikro AN darf keine Frage „Audio aktivieren?“ erzeugen. Teams-/BlackHole-
   oder System-Mute sind kein Ersatz. Alte System-Mute-Shellaktionen und den
   früheren 10-s-Trigger `custom:saal_ton` in Companion bewusst prüfen/bereinigen;
   die App schreibt keine Companion-Konfiguration.
9. QR direkt auf die passende Emulator-/Tablet-Tastenansicht richten. Am iPad
   scannen, Taste, Rückmeldung und Seitenwechsel praktisch testen.
10. Testteilnehmer hört verständliche Funkmikrofone ohne Rückkopplung, sieht
    OBS-Bild; JBL-Ton bleibt unabhängig regelbar. Startgrafik am Beamer,
    Strom/Ruhezustand und aktive Apps kontrollieren; alle Pflichtpunkte abhaken.

## Verlässliche Diagnose und offene Integrationen

CoreAudio liest Gerätenamen, Eingangs-/Ausgabestreams und USB-Transport.
IOBluetooth liest verbundene gekoppelte Geräte. CoreGraphics zählt aktive externe
Displays. App-Prüfungen vergleichen die tatsächlich laufende Bundle-URL mit dem
konfigurierten Pfad. Companion/MuteDeck werden nur per TCP, ATEM nur per Ping
geprüft. Ein fremder Dienst am Port oder eine andere Maschine an der IP wird
dadurch nicht als Companion, MuteDeck oder ATEM authentifiziert.

Es gibt bewusst **keine Behauptung** von Teams-/Companion-Modulbereitschaft aus
Prozess- oder Portstatus. Routing in LadioCast, Teams-Gerätewahl/Mikrofonzustand,
MuteDeck-Teams-Erkennung, OBS Virtual Camera und Projektor sind derzeit manuelle
Checks. Für künftige Integrationen sind strukturierte Diagnosen/Profilfelder
vorhanden; eine verifizierte LadioCast-Steuerungs-/Statusschnittstelle steht aus.
Keine ungetesteten AppleScript-Selektoren, Mute-/Toggle- oder Pegelaktionen.

Die [MuteDeck-Dokumentation](https://mutedeck.com/help/features/companion-setup/)
beschreibt das Companion-Modul, WebSocket-Port 3492 und explizite Mute/Unmute-
Aktionen mit Feedback. Das belegt keine Kompatibilität der lokal installierten
Modul-/Teams-Version: vor dem Wechsel testen. Keine doppelten Listener- und
MuteDeck-Aktionen. Falls nur Toggle verfügbar ist, getrennte AN-/AUS-Tasten erst
nach verlässlicher Ist-Zustandsprüfung freigeben. Der Listener-Shortcut selbst ist
Toggle und liefert allein kein echtes Mikrofonfeedback. MuteDeck-System-Mute-
Fallback bei unerkannter Meeting-App darf nicht unkontrolliert im Livebetrieb wirken.

## iPad, Emulator und QR

Companion auf der WLAN-Adresse lauschen lassen (GUI Interface), nicht nur localhost.
Port standardmäßig 8000, konfigurierbar. **Tablet** verwendet `/tablet`; eigener
Tablet-Pfad bleibt unabhängig vom Emulator gespeichert. **Emulator**:
Companion → Surfaces → Mediensteuerung → Open Emulator, vollständige Browser-URL
kopieren. Die App ersetzt nur Host/Port durch ausgewählte Mac-IP/Port; Schema,
Pfad, Query und Fragment bleiben erhalten. Keine ID erfinden. Bekannte Admin-Routen,
leere Eingaben und unvollständige Emulator-Links erzeugen keinen QR-Code.

URL, QR, Kopieren und Browser verwenden dasselbe Ziel. HTTP-Erfolg bestätigt nur
Web-Erreichbarkeit, nicht die Existenz eines Emulators (Companion kann seine App
auch bei unbekannten Routen ausliefern). Änderungen verwerfen alte URL-Prüfungen.
`NWPathMonitor` und „Aktualisieren“ erkennen Netzwerkwechsel; bevorzugte
Schnittstelle bleibt bei IP-Wechsel erhalten, ohne verfügbare Schnittstelle
wird WLAN bevorzugt. Angeboten werden aktive physische `en*`-IPv4-Adressen,
keine VPN-, Loopback- oder Link-Local-Adressen. iPad muss diese IP erreichen können.

Die Route `/emulator/<Kennung>` wurde bereits für die installierte Companion-
Version 5.1.5 im vorhandenen 0.2.0-Code geprüft. Eine kopierte localhost-URL
funktioniert nach Hostersetzung im WLAN. Ein eigenes Emulator-Discovery aus
privaten Companion-Datenbanken ist nicht erforderlich.

## Übersichtsplan ergänzen

Im Reiter **Übersichtsplan → Plan bearbeiten → JSON bearbeiten** Geräte (`nodes`),
Verbindungen (`links`), Titel und Hinweise ändern oder ergänzen. Neue Geräte
benötigen eindeutige ID, Titel, Detail, Material, x/y, Breite/Höhe und Art
`video`, `usb`, `audio`, `virtual` oder `wifi`. Verbindungen referenzieren Geräte-IDs;
`points` enthält bei Bedarf explizite Linienpunkte, `labelPosition` die Position
der Beschriftung. Ohne Punkte wird zwischen den Geräten verbunden.

Positionen liegen im Gerätebereich der 1260×890-Zeichenfläche (y 105–750).
Beim Verschieben eines Geräts explizite Linienpunkte ebenfalls anpassen.
„Validieren und übernehmen“ prüft IDs, Ziele, Textgrenzen und Koordinaten und
speichert lokal. Der Validator garantiert keine kollisionsfreie Gestaltung;
Vorschau/PDF nach Änderungen visuell prüfen. JSON exportieren für eine
weiter bearbeitbare Kopie. Import wird vor Übernahme angezeigt/validiert.
PDF-Export ist offline; ausgewählte Mikrofonvariante erscheint im Export.
Beamer/Funkmikrofone liegen rechts unter Merlin, G9 entfällt. Hardwareprofil
und Plan sind separat bearbeitbar: bei abweichenden Geräten den Plan mitpflegen.

## Fehlersuche

| Symptom | Nächster Schritt |
| --- | --- |
| Listener aus / rote Dreiecke | Listener öffnen; Companion-Connection und Prozess Microsoft Teams prüfen. |
| MuteDeck offline / kein Teams-Status | Host/Port, Teams-Erkennung, Sprache, Berechtigungen und Modul prüfen; bewusst Listener-Fallback wählen. |
| JBL fehlt / kein Ton | Bluetooth-Name/Verbindung und Ladung prüfen; LadioCast-Hauptausgang und Routing Haupt kontrollieren. |
| Teams fragt „Audio aktivieren?“ | Teams-Ausgabe BlackHole beibehalten; System-Mute-Saaltonaktionen und veralteten Trigger prüfen. |
| Sprache fehlt | Tatsächlichen USB-Empfänger im Profil und in Teams wählen, Batterien und Pegel prüfen. |
| OBS-Bild fehlt in Teams | Virtual Camera in OBS starten und in Teams auswählen. |
| Beamer zeigt falschen Inhalt | OBS-Programm-Vollbildprojektor auf richtigen HDMI-Bildschirm legen. |
| QR öffnet falsche Seite / nicht erreichbar | Aktuelle Emulator-URL übernehmen; WLAN statt ATEM-LAN, GUI Interface, Port, Firewall, Client-Isolation prüfen. |
| ATEM-Ping schlägt fehl | IP/Ethernet prüfen; ICMP kann blockiert sein. Ping ist kein Protokolltest. |
| Speichern fehlgeschlagen | Fehlermeldung beachten; Dateirechte/Platz prüfen. Beschädigten Speicher sichern und reparieren, App neu starten. |

## Automatische Prüfung und manuelle Abnahme

```bash
# Repository-Stamm: Linux-Regression
/usr/bin/python3 -m unittest discover -s tests -v
# Auf Linux zusätzlich
sh build-deb.sh
# macOS
cd macos/CompanionNetzwerk
swift test
bash build.command --build-only
codesign --verify --strict "build/Companion Netzwerk.app"
```

Swift-Tests prüfen URL/Port/QR/HTTP, WLAN-Auswahl und IP-Wechsel, fehlende
Programme/Geräte, exakte USB-/Bluetooth-Identität, Listener-Fallback,
Pflicht-/Optional-Bereitschaft, Verbindungsverlust, Speicherung/Neustart,
Durchlaufreset, beschädigte Daten, Planvalidierung und PDF-Signalwege.
CoreImage benötigt Grafikzugriff; eine restriktive Ausführungs-Sandbox kann
QR-Bildtests verhindern. Auf dem lokalen Mac mit Grafikzugriff ausführen.

Hardwareabnahme auf Merlin/iPad bleibt erforderlich:

- WLAN plus ATEM-Ethernet: QR nutzt WLAN-IP, öffnet direkte Bedienansicht.
- Alle Checkboxen/Details bedienen; App-Neustart erhält Durchlauf und Plan;
  neue MV löscht nur Bestätigungen. Pflichtpunkt offen: keine Bereitschaft.
- Listener/JBL/ATEM-Ausfall: nach Aktualisieren Fehler, frühere manuelle
  Bestätigungen bleiben erhalten; optionales MuteDeck blockiert Listener nicht.
- Tatsächliche Connection/Feedbacks, unabhängiger Saalton, kein Teams-Audiodialog.
- OBS-Bild am Beamer und in Teams; USB-Funkmikrofone mit Testteilnehmer.
- MuteDeck-Erkennung und idempotente Mute/Unmute-Tasten erst nach Versionsprüfung.
- Plan ergänzen/importieren, PDF öffnen und alle Beschriftungen/Materialseiten prüfen.

Stand des ausgeführten Prüfprotokolls: `../../docs/merlin-issue-3.md`.
