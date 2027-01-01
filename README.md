# MV Medienregie 0.1.5.2

Installierbare Testversion für Linux Mint 22.3 (Cinnamon), speziell Frodo und KJNRW.
Python 3 und GTK 3, nativ, ohne Online-Dienst.

## macOS: Merlin / Companion Netzwerk 0.3.2

Die eigenständige macOS-App ergänzt **Merlin-Startcheck**, eine persistente,
interaktive **MV-Checkliste** und einen bearbeitbaren **Übersichtsplan mit PDF-Export**.
Netzwerk, Emulator-/Tablet-URL und offline erzeugter iPad-QR werden weiterverwendet;
WLAN wird vor isoliertem ATEM-LAN bevorzugt. MuteDeck und Listener sind wählbare
Prüfvarianten, ohne automatischen Eingriff in Teams, OBS oder Audio.
Linux bleibt bei 0.1.5.2 unverändert.
[Build-, Profil- und Abnahmeanleitung](macos/CompanionNetzwerk/README.md).

## Aktualisieren / Installieren

Vor dem Upgrade eine ggf. aktive MV-Sitzung in der alten Version beenden und die GUI schließen.

    cd ~/Downloads
    sudo apt install ./mv-medienregie_0.1.5.2_all.deb

Danach im Mint-Menü **MV Medienregie** oder im Terminal als normaler Benutzer:

    mv-medienregie

Nicht mit sudo starten. Die Installation benötigt Administratorrechte, der Betrieb nicht.
Bestehende Profile und das Wiederherstellungsjournal bleiben erhalten.
OBS ist bewusst nicht enthalten.

## Fehlerkorrektur 0.1.5.2

- Die Aktivierung prüft den systemweiten OneDrive-Stopp vor Änderungen an
  Cinnamon und Audio. Bei verweigerter Administratorfreigabe bzw. einem Fehler
  wird die Aktivierung abgebrochen und der ursprüngliche Zustand wiederhergestellt.
- Nach erfolgreicher Wiederherstellung zeigt die Übersicht Normalbetrieb;
  falls die Wiederherstellung scheitert, bleibt das Journal zur Wiederholung
  erhalten. Die fehlgeschlagene Aktivierung wird ausdrücklich angezeigt.
- Test: Bei aktivem systemweiten OneDrive-Dienst und ausgewähltem OneDrive-Stopp
  den MV-Modus aktivieren, die Administratorfreigabe abbrechen und prüfen, dass
  OneDrive weiterläuft und der Normalbetrieb angezeigt wird.

## Fehlerkorrektur 0.1.5.1

- QR-Code, angezeigte iPad-Adresse und Kopierfunktion öffnen nun direkt
  die Bitfocus-Companion-Tablet-Tasten unter `/tablet`, nicht die Admin-Oberfläche.
- Manuell prüfen mit `http://KJNRW-IP:8000/tablet` im iPad-Browser.
- Die macOS-App Companion Netzwerk verwendet bereits standardmäßig `/tablet`.

## Änderungen in 0.1.5

- Neuer Reiter **Netzwerk & Companion**: aktive LAN-/WLAN-Verbindungen,
  IPv4-Adresse, WLAN-Name (soweit bekannt), Gateway und lokale Companion-Erreichbarkeit.
- Zeigt die iPad-Adresse für die Weboberfläche und einen scanbaren QR-Code.
  Adresse lässt sich kopieren oder im Browser öffnen.
- Taste **Netzwerk aktualisieren** für wechselnde Veranstaltungsorte.
- Ausschließlich lesende Netzwerkdiagnose; kein Zugriff auf WLAN-Passwörter.
- Companion muss auf der Rechner-IP lauschen, nicht nur auf localhost. Wenn
  Companion lokal läuft, aber nicht aus dem Netzwerk erreichbar ist,
  bitte Companion-Bind-Adresse und Firewall prüfen.
- iPad und KJNRW müssen gegenseitig erreichbar sein. Gäste-WLAN mit
  Client-Isolation kann die Verbindung verhindern.
- Bei mehreren Netzwerken wird eine lokal erreichbare IPv4-Adresse bevorzugt;
  bei mehreren Optionen die passende Adresse für das iPad verwenden.

### Test auf KJNRW

1. App öffnen → **Netzwerk & Companion** → **Netzwerk aktualisieren**.
2. Aktuelles WLAN, IP-Adresse und Companion-Status überprüfen.
3. iPad ins gleiche WLAN bringen und QR-Code scannen.
4. Die Companion-Weboberfläche sollte sich öffnen. Falls nicht, manuell
   die angezeigte URL im Safari aufrufen und WLAN-Geräteisolation prüfen.
5. Netzwerk wechseln und erneut aktualisieren. Die neue IP und der QR-Code
   müssen sich ändern. Bestehende MV-Profile bleiben erhalten.

## Änderungen in 0.1.4

- Die einmalig benötigte und auf Frodo erfolgreich getestete ATEM-Medienlöschfunktion
  wurde vollständig aus der App entfernt. Das Löschen erfolgt bei Bedarf direkt in
  Companion, siehe die nachfolgende Anleitung.
- Bereits gespeicherte ATEM-Löschtasten aus 0.1.3 werden ignoriert. Beim nächsten
  bewussten Speichern eines Profils wird das alte Feld entfernt; alle anderen Werte
  und das Wiederherstellungsjournal bleiben unverändert.

### ATEM-Medienpool bei Bedarf über Companion bereinigen

Auf Frodo mit Companion 5.1.5 und dem installierten ATEM-Modul erfolgreich getestet.
Die Funktion ist für einmalige Wartung gedacht und benötigt MV Medienregie nicht.

1. Originaldateien aller benötigten Standbilder sichern. Die Löschung am ATEM
   ist nicht rückgängig zu machen. Nicht während der Mitgliederversammlung ausführen.
2. ATEM per LAN anschließen. Unter **Connections** in Companion prüfen, ob die
   ATEM-Verbindung aktiv ist.
3. Unter **Buttons** rechts oben **Pages** öffnen, eine zusätzliche Seite
   **Wartung** anlegen bzw. auswählen. Die vorhandene Seite 1 mit den Regietasten
   bleibt unverändert.
4. Eine temporäre freie Taste auf der Wartungsseite erstellen, zum Beispiel
   `2/0/1` (zweite Taste in der obersten Reihe auf Page 2; die erste Spalte
   bleibt für die Seitennavigation reserviert). Unter **Style** rot gestalten
   und mit **Medien löschen** beschriften.
5. Unter **Step 1 → Press actions → + Add action** die Aktion
   **ATEM: Media player: Delete still** suchen und hinzufügen.
   Im Feld **Source** genau den gewünschten Still-Speicherplatz auswählen.
   Zuerst ein entbehrliches Testbild verwenden.
6. Nur wenn weitere Bilder gelöscht werden sollen: dieselbe Aktion für jeden
   gewünschten Speicherplatz duplizieren und den jeweiligen **Source** ändern.
   Nicht versehentlich weiterhin benötigte Bilder auswählen.
7. Nach Kontrolle der ausgewählten Speicherplätze die Taste mit **Test**
   auslösen. In der Medienverwaltung des ATEM kontrollieren, welche Bilder
   entfernt wurden. Die Companion-Taste selbst hat keine zusätzliche
   Sicherheitsabfrage.
8. Falls nötig, die gesicherten Grafiken neu in den ATEM-Medienpool einlesen und
   die Still-Nummern der Regietasten (Begrüßung, Agenda, Pause, Abschluss) in
   Companion an die neuen Speicherplätze anpassen und testen.
9. Danach die temporäre Löschtaste auswählen und über das Papierkorb-Symbol
   entfernen. Prüfen, dass nur diese Taste und nicht die ganze Seite gelöscht
   wird. Für den laufenden MV-Betrieb ist keine Löschtaste erforderlich.

Die bekannten MV-Grafiken heißen `01_Begruessung.png`, `02_Agenda.png`,
`03_Pause.png` und `04_Abschluss.png`. Speicherplatznummern sind nach dem
Neueinlesen zu prüfen, nicht fest anzunehmen. Verwendet wird die native
Companion-Aktion **Delete still**, keine OBS- oder zusätzliche ATEM-Steuerung.

## Änderungen in 0.1.3

- Übersicht: tatsächliche geplante Änderungen hervorgehoben, unveränderte
  Ausgangswerte separat und grau; Fehler und fehlende Geräte sichtbar.
- OneDrive: aktuelle CPU-Auslastung des Hauptprozesses aus zwei Messpunkten
  statt Lebenszeitmittel. CPUQuota von 25 bis 400 % (100 % = ein logischer CPU-Kern),
  wirksames Limit anzeigen, temporär oder dauerhaft ändern bzw. aufheben.
  Diese Einstellung ist unabhängig vom MV-Profil; Änderungen nur im Normalbetrieb.
  Die systemd-Quota gilt für die gesamte Dienstgruppe, nicht nur den Hauptprozess.
  Bestehende dauerhafte Limits können nach einem temporären Override beim Neustart
  wieder gelten; die tatsächlich wirksame Quote wird geprüft.
- Audio: Bluetooth-Ausgänge anhand ihrer MAC-Adresse wiedererkennen, auch wenn
  die PipeWire-Endung wechselt; keine Verwechslung unterschiedlicher Lautsprecher.
  Verbindung und gezielte Standardausgabe in einer Aktion, Wartezeit auf den
  Audioausgang, aktualisierte Geräte beim geöffneten Audio-Reiter. Die Profilwahl
  bleibt erhalten, bis sie ausdrücklich geändert wird. Anzeige des aktiven Ports
  (soweit bekannt, z. B. Line-Out) und der Stummschaltung. Lautstärke und
  Stummschaltung werden bei manuellen Änderungen im MV-Modus journalisiert.
- Mikrofontest: Live-Pegel nach Abschluss zurücksetzen, Maximalwert separat anzeigen;
  Hinweis auf mögliche Übersteuerung bei nahezu 100 %.
- Eine optionale ATEM-Löschtaste wurde erprobt und in 0.1.4 wieder entfernt.

## Änderungen in 0.1.2

- Automatische Erkennung von OneDrive als Benutzerdienst (`onedrive.service`) oder
  Systemdienst des angemeldeten Benutzers (`onedrive@BENUTZER.service`).
- Der maskierte Benutzerdienst bleibt maskiert. Kein unaufgefordertes Starten oder Aktivieren.
- Dienstvariante im Fenster sichtbar; Status, Start/Stopp, Autostart und lesbare
  Journalprotokolle beziehen sich auf dieselbe Dienstinstanz.
- Systemweite Aktionen verwenden systemctl mit systemd/PolicyKit-Freigabe
  (die Desktop-Authentifizierung und Berechtigungen müssen vor Ort geprüft werden).
- Der MV-Modus speichert die genaue Dienstinstanz. Alte Journale aus 0.1.1
  werden ausschließlich für den damaligen Benutzerdienst wiederhergestellt.
- Bei konkurrierenden aktiven Diensten oder doppeltem Autostart wird die automatische
  Steuerung abgelehnt. Keine eigenmächtige Reparatur der Dienstkonfiguration.

## Änderungen gegenüber 0.1.0 (Version 0.1.1)

- Verständliche deutschsprachige Status- und Einstellungsnamen, korrekte Änderungsrichtung
  bei der Wiederherstellung und unmittelbar sichtbares Sicherungsjournal beim App-Neustart.
- CPU-Auslastung unabhängig von der Temperatur; fehlerhafte Einzelsensoren werden
  übersprungen; Fallback auf CPU-Thermal-Zonen.
- OneDrive: Dienstzustand, Autostart, Einrichtungsindikator und lokale Konto-Hinweise.
  Warnung und Bestätigung vor Start/Neustart bzw. Aktivierung des Autostarts.
- Aktuelle Standard-Audiogeräte, individuell steuerbare Lautstärke (0–100 %),
  kurzer lokaler Testton und viersekündiger Mikrofontest mit Pegelanzeige.
- Lautstärkeänderungen über die App während der MV werden im Journal gesichert und
  beim Verlassen wiederhergestellt, einschließlich ursprünglicher Kanalpegel.
- Bluetooth-Auswahl beschränkt sich auf erkannte Audiogeräte; Verbindungsstatus,
  getrennte Aktionen zum Koppeln, Verbinden und Trennen.
- Wartung: übersichtlicher Status, OS/Kernel, Updates, Security-Näherung,
  Neustartmarker, letzte nachweisbare Paketlistenaktualisierung und Anzahl der
  automatisch als entfernbar erkannten Pakete. Technische Details aufklappbar.

## Empfohlener Funktionstest auf KJNRW / Frodo

1. **Übersicht:** CPU-Auslastung aktualisiert sich nach etwa 8 Sekunden. Wenn
   kein Sensor erkannt wird, hilft »Temperatursensoren prüfen«.
2. **System / OneDrive:** auf KJNRW nur Status prüfen; keinen unbekannten
   Microsoft-Account verbinden. Auf Frodo gezielt Stoppen/Starten/Autostart testen.
3. **Audio / Bluetooth:** »Geräte aktualisieren«, Standardgeräte kontrollieren.
   Gewünschtes Gerät auswählen, »Jetzt anwenden« und eventuell »Im Profil speichern«.
   Lautstärke erst mit »Übernehmen« ändern. Testton einzeln testen; Mikrofontest starten
   und während vier Sekunden sprechen. Es wird kein Audiofile des Mikrofons gespeichert.
4. Bluetooth: nur gekoppelte erkannte Audiogeräte stehen zur Steuerung bereit.
   Neue Geräte in der Mint-Bluetooth-Verwaltung koppeln. Nach dem Verbinden
   ggf. erneut Audiogeräte aktualisieren, Standardgerät auswählen und anwenden.
5. MV-Profil in **System / OneDrive** festlegen und speichern. Auf **Übersicht**
   »Änderungen prüfen«, dann »MV-Modus aktivieren«. Während der Sitzung
   Lautstärke über GUI verändern. App schließen/erneut öffnen: Die gesicherte
   Ausgangskonfiguration muss sofort erscheinen.
6. »Normalbetrieb wiederherstellen«. Eventuelle Wiederherstellungsfehler beheben
   (z. B. Audiogerät wieder verbinden) und erneut versuchen.
7. **Wartung:** lokale Prüfung. Paketlisten online aktualisieren (Terminal),
   anschließend lokale Prüfung wiederholen. Keine Änderungen ohne Bestätigung.
8. **Medienregie:** Companion, Teams, Saalton-Skript und ATEM-Netzwerk prüfen.

## Sicherheit und Grenzen

- Der MV-Modus speichert alle unterstützten ausgewählten Cinnamon-Einstellungen sowie
  OneDrive-Laufzustand und Standard-Audio-Geräte, auch wenn sie bei Aktivierung unverändert
  bleiben. Vor jeder Mutation wird der lokale Journalstatus atomar geschrieben.
- Manuelle Änderungen an den gesicherten Werten während einer MV werden beim Beenden
  auf den Ursprungszustand zurückgesetzt. Fehlgeschlagene Wiederherstellungen lassen sich
  erneut versuchen. Eine neue Sitzung überschreibt niemals eine offene Sicherung.
- Die App ändert weder OneDrive-Kontodaten noch löscht sie Dateien. Start/Stopp und
  Autostart sind separate Aktionen; eine manuelle Autostart-Änderung bleibt bestehen.
  Der Systemdienst wird nur für den angemeldeten Benutzer gesteuert, nicht für andere Konten.
  Bei fehlender PolicyKit-Freigabe wird die MV-Aktivierung abgebrochen; wenn die
  Wiederherstellung fehlschlägt, bleibt das Journal erhalten.
  Ein ursprünglich fehlgeschlagener Dienst wird nicht absichtlich wieder in einen
  Fehlerzustand gebracht; er bleibt gestoppt.
- Der Einrichtungsindikator prüft ausschließlich, ob eine nichtleere lokale Token-Datei
  im Standardpfad vorhanden ist, ohne deren Inhalt zu lesen. Er beweist weder eine
  erfolgreiche Anmeldung noch ein bestimmtes Konto. Abweichende Dienstkonfigurationen
  werden ggf. als nicht prüfbar angezeigt. Kontohinweise werden nur bei ausdrücklich
  vorhandenen E-Mail-Feldern in der lokalen Konfiguration gezeigt; sonst bleibt die
  Identität unverifiziert. Es wird keine automatische Anmeldung durchgeführt.
- Bluetooth-Verbindungen können manuell gesteuert werden. Die App paart keine Geräte
  selbst und stellt den früheren Bluetooth-Verbindungszustand nicht automatisch wieder her.
  Standard-Audio-Geräte werden wiederhergestellt, sofern sie verfügbar sind.
  Bereits laufende Audio-Streams (z. B. Teams) können ein Gerät separat gewählt haben.
  Nur in der App vorgenommene Lautstärke- und Stummschaltungsänderungen innerhalb
  des MV-Modus sind journalisiert; außerhalb der App vorgenommene Pegeländerungen nicht generell.
- Beamer und Monitorlayout werden über die Mint-Anzeigeeinstellungen eingerichtet.
  Das physische Bildschirm-Layout wird nicht gesichert.
- Companion/Teams werden manuell gestartet. Kein ungefragtes Beenden laufender Prozesse.
  Wenn kein Companion-Startbefehl gesetzt ist, wird nur dessen lokale Weboberfläche geöffnet.
  Standard-Port 8000 und ATEM-Adresse 192.168.10.20 müssen geprüft werden.
  Der ATEM-Test ist ein Ping, kein ATEM-Protokolltest; Companion wird per TCP geprüft.
- Updates: Die lokale Prüfung simuliert APT upgrade; dadurch werden nur entsprechend
  aktualisierbare Pakete angezeigt (keine Garantie über durch Phasing/Abhängigkeiten
  zurückgehaltene Pakete). Security-Quellen werden anhand der Ausgabe angenähert.
  Der Neustartmarker ist ein Hinweis, keine Garantie über den tatsächlichen Bedarf.
  Zeitpunkt der letzten Aktualisierung: APT-Erfolgsmarker oder erfolgreich über die App
  gestarteter Paketlistenrefresh. Fehlen beide, wird kein Datum angenommen.
  Internetabfrage erfolgt durch expliziten Paketlistenrefresh. APT-Refresh,
  Upgrade und Autoremove laufen nach Bestätigung im Terminal mit sudo, ohne -y.
  Die Mint-Updateverwaltung kann für Versionsupgrades geöffnet werden. Kein automatischer
  Neustart. Systemweite Update-Dienste werden nur angezeigt, nicht deaktiviert.
  Während des MV-Modus sind die Wartungs-Installationsaktionen der App gesperrt;
  andere Programme oder Systemdienste sind davon nicht betroffen.
- Energiesparschlüssel variieren je nach Cinnamon-Version. Die App prüft sie vor
  Anwendung und meldet nicht vorhandene oder nicht beschreibbare Einstellungen.
  Systemweite logind-Richtlinien werden nicht geändert. Insbesondere das Zuklappen
  muss vor der MV am echten Rechner getestet werden.
- Temperaturanzeige aus erkannten CPU-Sensoren; fehlende oder unlesbare Sensoren
  werden nicht geschätzt.
- Version 0.1.0 wurde auf KJNRW erfolgreich für Aktivierung, App-Neustart,
  Wiederherstellung, Audioerkennung und APT-Test geprüft. Version 0.1.1 hat neue
  automatisierte Tests; GUI und Hardwareintegration müssen erneut auf beiden
  Zielrechnern geprüft werden.

## Konfiguration und Wiederherstellung

Profile: `~/.config/mv-medienregie/profiles.json`
Wiederherstellungsjournal: `~/.local/state/mv-medienregie/active.json`
(XDG-Verzeichnisse werden berücksichtigt.)

Bei Fehlern nicht die Journaldatei löschen. App starten und erneut wiederherstellen.
Falls GUI nicht startbar ist, kann als gleicher Desktop-Benutzer in einem Terminal
die Wiederherstellung ausgeführt werden:

    mv-medienregie --restore

## Entwicklung

    cd mv-medienregie
    /usr/bin/python3 -m unittest discover -s tests -v
    /usr/bin/python3 -m mv

Paket erstellen:

    ./build-deb.sh

