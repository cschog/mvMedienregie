# Companion Netzwerk 0.2.0 für macOS (Merlin)

Eigenständige SwiftUI-App für die iPad-Bedienung von Bitfocus Companion,
kein Port der Linux-App. Linux bleibt bei Version 0.1.5.2 unverändert.

## Installation und Tests auf Merlin

Voraussetzungen: macOS 13 oder neuer, Apple Command Line Tools (`xcode-select --install`).

```bash
git clone https://github.com/cschog/mvMedienregie.git ~/Downloads/mv-medienregie-test
cd ~/Downloads/mv-medienregie-test
git switch feature/companion-emulator-issue-1
cd macos/CompanionNetzwerk
swift test
bash build.command --build-only
codesign --verify --strict "build/Companion Netzwerk.app"
```

In einem synchronisierten Arbeitsordner kann der Dateianbieter Finder-Metadaten
an `.app`-Ordner anhängen und dadurch die Signaturprüfung verhindern. Dann den
Build außerhalb dieses Ordners erzeugen und dort prüfen:

```bash
COMPANION_BUILD_DIR=/tmp/companion-netzwerk-build bash build.command --build-only
codesign --verify --strict "/tmp/companion-netzwerk-build/Companion Netzwerk.app"
```

Nach Prüfung mit `bash build.command` installieren. Das Skript baut für die
Architektur des Macs und mindestens macOS 13, signiert lokal (Ad-hoc), kopiert
nach `~/Applications/Companion Netzwerk.app` und öffnet die App. `--build-only`
installiert und startet nichts. Eine bereits vorhandene App vor dem Ersetzen
schließen und bei Bedarf für einen Rollback im Finder sichern.

Für einen Rollback den vorherigen Commit auschecken und dessen Buildskript
verwenden oder die gesicherte App zurückkopieren. Die bestehenden Einstellungen
`companionPort` und `companionPath` bleiben kompatibel; die neue Version ergänzt
`companionMode` und `companionEmulatorAddress` in den lokalen App-Einstellungen.

## Verwendung

1. Companion auf Merlin starten. Im Launcher **GUI Interface** auf die passende
   LAN-/WLAN-Verbindung stellen, nicht nur auf localhost.
2. **Companion Netzwerk** öffnen und das Netzwerk für das iPad auswählen.
   Angezeigt werden IPv4-Adresse, Gateway der Standardroute und, soweit vom
   Betriebssystem freigegeben, WLAN-Name. Companion-Port prüfen (Standard 8000).
3. Unter **Ansicht** zwischen **Tablet** und **Emulator** wählen.
   **Tablet** verwendet wie bisher `/tablet`; ein vorhandener eigener Tablet-Pfad
   bleibt gespeichert und wird durch die Emulator-Einstellung nicht überschrieben.
4. Für **Emulator** in Companion unter **Surfaces** bei **Mediensteuerung** auf
   **Open Emulator** klicken. Die vollständige Adresse aus der Browser-Adresszeile
   in **Emulator-URL oder Pfad aus Companion** einfügen. Alternativ den vollständigen
   Pfad inklusive Query/Fragment ab `/` eintragen. Keine Surface-ID eingeben.
5. Die App ersetzt den Host durch die ausgewählte Mac-IP und den Port durch das
   Portfeld. Schema einer vollständigen HTTP(S)-URL, Pfad, Query und Fragment
   bleiben erhalten. Auch eine kopierte localhost-Adresse funktioniert so am iPad.
6. **Prüfen** aktualisiert Netzwerk und Diagnose. Die angezeigte Adresse,
   **Adresse kopieren**, **Im Browser öffnen** und der offline erzeugte QR-Code
   verwenden immer dieselbe ausgewählte URL. Das iPad muss diese Mac-IP erreichen
   können; Geräteisolation im Gäste-WLAN und Firewall bleiben mögliche Grenzen.

Fehlende oder ungültige Emulator-Eingaben erzeugen einen konkreten Hinweis und
keinen QR-Code bzw. keine Öffnen-/Kopieren-Aktion. Ein nicht erreichbarer Server
verhindert das Kopieren der gültigen Adresse nicht. Die HTTP-Prüfung meldet
HTTP-Fehler bzw. Verbindungsfehler; ein erfolgreicher HTTP-Aufruf bestätigt nur
die Webadresse. Companion liefert seine Web-App auch bei unbekannten Routen aus:
Ob der Emulator noch existiert, wird deshalb im Browser geprüft, nicht durch
HTTP 200 behauptet. In diesem Fall den Emulator in Surfaces erneut öffnen und
die aktuelle Adresse übernehmen oder vorübergehend Tablet verwenden.

Änderungen an Ansicht, Adresse, Port oder Schnittstelle aktualisieren URL, QR-Code
und HTTP-Prüfung. Alte Prüfergebnisse werden verworfen. Netzwerkänderungen werden
über `NWPathMonitor` erkannt; bei Bedarf **Aktualisieren** drücken (insbesondere
bei IP-Wechsel ohne Änderung des vom System gemeldeten Netzwerkpfads). Die zuvor
gewählte Schnittstelle bleibt bei einer neuen IP bevorzugt; wenn sie verschwindet,
wird die Standardverbindung oder die erste aktive Verbindung verwendet.

## Geprüfte URL-Konvention und Entscheidung zu Issue #1

Am 01.01.2027 wurde die lokal installierte Companion-App als **5.1.5** identifiziert.
Im mitgelieferten `webui.zip` belegen die Source Maps:

- `src/Surfaces/KnownSurfacesTable.tsx`: **Open Emulator** verlinkt auf
  `/emulator/${surface.id.substring(9)}`.
- `src/routes/_standalone/emulator/$emulatorId.lazy.tsx` und `src/Emulator/Emulator.tsx`:
  Die Emulator-Seite erhält die Kennung aus dieser Route.
- Die vom Benutzer aus dem Browser bestätigte Adresse für Mediensteuerung hat
  genau diese Form: `http://127.0.0.1:8000/emulator/<Kennung>`.

Die konkrete Kennung wird nicht in App, Tests oder Dokumentation eingebaut.
Die App konstruiert selbst keine Route aus einer Surface-ID. In 5.1.5 werden
Emulator-Liste und Konfiguration intern über tRPC-Subscriptions übertragen
(`lib/Surface/Controller.ts`: `emulatorList`, `emulatorConfig`), nicht als
fest zugesicherte URL-Discovery-API. Daher verwendet diese Version die im Issue
vorgesehene explizite URL-Einstellung. Sie liest weder die Companion-Datenbank
noch private Konfigurationen zur Laufzeit und schreibt nichts nach Companion.

## Automatisierte Prüfung

```bash
# Im Repository-Stamm: bestehende Linux-Funktionalität
/usr/bin/python3 -m unittest discover -s tests -v
# Auf Linux zusätzlich
sh build-deb.sh
# Auf macOS
cd macos/CompanionNetzwerk
swift test
bash build.command --build-only
codesign --verify --strict "build/Companion Netzwerk.app"
```

Die Swift-Tests prüfen Tablet-Kompatibilität, bestätigte URL-Form,
Host-/Portersetzung, Schema, Escaping, Query und Fragment, ungültige Eingaben,
fehlende Netzwerke, Auswahlwechsel, QR-Erzeugung sowie HTTP-Erfolg/-Fehler und
Verbindungsausfall mit einem lokalen URLProtocol-Testdouble. Die GitHub-Actions-
Prüfung führt Linux-Tests/Debian-Build und Swift-Tests/macOS-Build aus.

## Manuelle Abnahme auf Merlin und iPad

- Tablet wählen: `/tablet`, Kopieren, Browser und QR-Code am iPad prüfen.
- Die bestätigte Mediensteuerung-URL einfügen: Host muss die aktuelle Merlin-IP
  sein; Emulator muss sich am iPad öffnen, UP/DOWN muss Seiten wechseln.
- Zwischen LAN/WLAN und Tablet/Emulator wechseln: richtige IP/Port, identische
  Kennung/Query, passender QR-Code; App neu starten und Einstellungen prüfen.
- Emulator-Eingabe leeren, ungültige Adresse/Port eingeben: verständlicher Hinweis,
  kein alter QR-Code. Companion beenden: Fehlerstatus, weiterhin kopierbare URL.
- Fehlenden/gelöschten Emulator im Browser erkennen und neue URL übernehmen.

Der Live-Test auf Merlin, der QR-Scan am iPad und die tatsächliche Seitennavigation
sind gesonderte Hardware-Abnahmeschritte. Automatisierte Tests ersetzen sie nicht.

## Datenschutz und Grenzen

Keine Netzwerk-/Companion-Einstellungen werden geändert, keine WLAN-Passwörter
oder Account-Tokens gelesen. Die App speichert die eingegebene URL lokal; keine
Zugangsdaten in URLs einfügen. QR-Codes entstehen offline mit CoreImage. Nur aktive
IPv4-Adressen physischer `en*`-Schnittstellen werden angeboten, keine VPN-Tunnel,
Loopback- oder Link-Local-Adressen. Ein versteckter WLAN-Name beeinträchtigt die
IP-Adresse und den QR-Code nicht.
