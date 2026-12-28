# Companion Netzwerk für macOS (Merlin)

Kleine, unabhängige SwiftUI-App für die iPad-Bedienung von Bitfocus Companion.
Sie ist **kein** Port der kompletten Linux-App „MV Medienregie“.
OneDrive, Temperaturen, Audio und Bluetooth sind hier bewusst nicht enthalten.

## Installation auf Merlin

Voraussetzungen: macOS 13 oder neuer, Apple Command Line Tools.
Die App wird lokal auf Merlin kompiliert und ins Benutzerverzeichnis installiert.
Eine Veröffentlichung im App Store oder Anmeldung bei einem Developer-Konto ist nicht nötig.

~~~bash
git clone --branch feature/network-companion-0.1.5 \
  https://github.com/cschog/mvMedienregie.git \
  ~/Downloads/mv-medienregie-test

cd ~/Downloads/mv-medienregie-test/macos/CompanionNetzwerk
bash build.command
~~~

Falls „Command Line Tools fehlen“ angezeigt wird:

~~~bash
xcode-select --install
~~~

Das Skript erstellt und signiert die App lokal (Ad-hoc-Signatur) und legt sie
unter \`~/Applications/Companion Netzwerk.app\` ab. Beim Erfolg wird sie geöffnet.
Später kann sie wie andere Apps über Finder/Spotlight gestartet werden.

## Verwendung

1. Companion auf **Merlin** starten. Im Launcher **GUI Interface** auf die
   richtige LAN-/WLAN-Verbindung stellen, nicht nur auf localhost.
2. **Companion Netzwerk** öffnen und bei Bedarf **Aktualisieren** drücken.
3. Das verwendete Netzwerk auswählen. Die App zeigt die IPv4-Adresse,
   das Gateway (der Standardroute) sowie – soweit macOS es erlaubt – den WLAN-Namen.
4. Port prüfen (standardmäßig \`8000\`). Der Pfad \`/tablet\` öffnet die
   Web-Buttons; falls deine Companion-Version einen anderen Pfad nutzt,
   den passenden Pfad eintragen.
5. Auf dem iPad ins gleiche Netzwerk wechseln und den QR-Code scannen.

Falls Companion nur am Mac selbst erreichbar ist, zeigt die App einen Hinweis.
Bitte in Companion die Einstellung **GUI Interface** kontrollieren. Dass ein
Port am Mac erreichbar ist, garantiert noch nicht, dass Gäste-WLANs den Zugriff
vom iPad erlauben (Client-Isolation, Firewall).

## Datenschutz und Grenzen

- Keine Änderungen an Netzwerk-/Companion-Einstellungen.
- Kein Lesen von WLAN-Passwörtern.
- QR-Code wird offline mit dem Apple-CoreImage-Framework erzeugt.
- Nur LAN/WLAN-IPv4-Adressen von physischen \`en*\`-Interfaces werden angezeigt;
  VPN-Tunnel und lokale Loopback-Adressen werden nicht als Tablet-URL angeboten.
- macOS kann den WLAN-Namen ohne Standortfreigabe verbergen. Die IP-Adresse
  und der QR-Code funktionieren trotzdem.
- Die Netzwerkprüfung erfolgt erst beim Start und über die Aktualisieren-Taste;
  der QR-Code wird beim Wechsel der ausgewählten Schnittstelle neu gerendert.
- Der macOS-Build ist Quellcode für einen Vor-Ort-Test und wurde nicht
  auf Merlin kompiliert oder hardwaregetestet.
