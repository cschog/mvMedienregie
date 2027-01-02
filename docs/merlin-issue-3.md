# Merlin: Umsetzung Issue #3

## Entscheidung und Umfang

Die bestehende SwiftUI-App `macos/CompanionNetzwerk` wird für macOS 13+
erweitert. Bundle-ID, App-Name und vorhandene Netzwerk-/QR-Einstellungen bleiben
kompatibel. Die Linux-Anwendung und ihre Profile werden nicht geändert.

Vier Arbeitsbereiche: lesender Startcheck, persistente MV-Checkliste,
bestehendes Netzwerk/QR und bearbeitbarer Geräte-/Verkabelungsplan.
Neue Einstellungen, Checklisten-Durchlauf und Plan liegen gemeinsam atomar im
lokalen Application-Support-Verzeichnis. Ein defekter Speicher wird nicht
stillschweigend überschrieben. Manuelle Bestätigungen sind von technischen
Momentaufnahmen getrennt; aktuelle Pflichtfehler verhindern die Bereitschaft.

Native Audio-/Bluetooth-/Display- und App-Abfragen ersetzen keine Tests in
Teams, OBS oder Companion. Nicht verifizierbare Modul-, Meeting-, Routing-
und Kamerazustände bleiben ausdrücklich manuell zu prüfen. Listener bleibt
Vorgabe; MuteDeck ist eine wählbare Alternative. Keine Mute-/Toggle-Aktionen,
keine Änderung von Companion, OBS, Teams, Geräten oder Systemausgabe.
LadioCast-Steuerung bleibt bis zur verifizierten Schnittstelle offen.

## Zusatzanforderung: Übersichtsplan

Der vom Benutzer gelieferte zweitseitige Geräte-/Verkabelungsplan dient als
inhaltliche und visuelle Vorlage. Ein konfigurierbares Planmodell mit Geräten,
Verbindungen, Positionen, Materialangaben und Hinweisen ermöglicht Ergänzungen.
Vorschau, editierbares JSON (Import/Export) und zweitseitiger PDF-Export sind
offline verfügbar. Beamer und USB-Funkmikrofone rechts unter Merlin; kein G9,
kein zusätzlicher Router. Konkrete HDMI-Belegung bleibt vor Ort zu bestätigen.
Mikrofonsteuerung im Export entspricht der gewählten Variante.

## Prüfung und verbleibende Abnahme

Automatisch: Swift-Tests für Diagnosen, Auswahlabhängigkeiten, Bereitschaft,
Persistenz, Planvalidierung/PDF und bestehende URL-/QR-Funktionen; Linux-Tests;
macOS-Build und lokale Ad-hoc-Signaturprüfung. GUI und PDF visuell prüfen.
Manuelle Hardwareabnahme separat in der macOS-README dokumentieren. Eine
Installation oder ein Eingriff in die laufende Medienregie ist nicht Teil des Builds.

## Ausgeführtes Prüfprotokoll · 01.01.2027

- 19 Swift/XCTest-Tests erfolgreich, einschließlich vorhandener URL-/HTTP-/QR-
  Tests und neuer Diagnose-, Bereitschafts-, Persistenz- und PDF-Tests.
- 45 bestehende Linux/Python-Tests erfolgreich. Keine Änderungen unter `mv/`,
  `packaging/` oder am Debian-Buildskript.
- Nativer arm64-App-Build 0.3.0 erfolgreich, Mach-O bestätigt macOS-Minimum 13.0.
  `codesign --verify --strict` am Build in `/tmp/mv-merlin-delivery` erfolgreich.
  Build im synchronisierten Projektordner bekommt Finder-Metadaten und besteht
  die strikte Signaturprüfung dadurch nicht; Auslieferungs-ZIP deshalb aus dem
  sauberen temporären Build erstellen und nach Entpacken erneut prüfen.
- GUI tatsächlich geöffnet: Checkliste, Fortschritt beim Abhaken/Rücksetzen,
  gesperrte Endbestätigung, Startcheck mit verfügbaren Apps/BlackHole und
  fehlendem JBL/ATEM/externem Display geprüft. Test-Häkchen wieder entfernt.
  Skalierung der Planvorschau korrigiert und erneut visuell geprüft.
- Netzwerk-Reiter mit vorhandener Emulator-Einstellung wiederverwendet:
  WLAN-Auswahl, dynamische Hostersetzung, HTTP-Erfolg und QR sichtbar.
  Keine persönlichen Netzwerkadressen/Emulator-Kennungen ins Repository übernommen.
- Zweitseitigen PDF-Export gerendert und beide Seiten visuell geprüft;
  überdeckte Leitungsbeschriftungen korrigiert. Ergänzungen werden auf zusätzliche
  Materialseiten umgebrochen (Test mit erweitertem Plan).
- Shell-Syntax und `git diff --check` erfolgreich.

Nicht ausgeführt: Debian-Paketbau auf diesem macOS-Rechner, GTK-Laufzeit,
Installation/Ersetzung der bestehenden App, echter Netzwechsel/QR-Scan am iPad,
ATEM-Protokoll-/Companion-Modultest, USB-Funkmikrofon/JBL-/Beamer-Funktionstest,
laufender Teams-Audio-Unabhängigkeitstest sowie MuteDeck-Feedback-Abnahme.
Diese Punkte bleiben vor der Veranstaltung anhand der macOS-README abzunehmen.
LadioCast-Automation und direkte MuteDeck-Steuerung sind weiterhin bewusst nicht
implementiert, solange die lokalen Schnittstellen/Versionen nicht verifiziert sind.

## GitHub und Abhängigkeit

Issue #3 wurde um den bearbeitbaren Übersichtsplan samt Abnahmekriterien ergänzt.
Die Änderung baut auf dem noch offenen PR #2 (Emulator-/QR-Grundlage) auf.
Ein PR für #3 wird deshalb gegen `feature/companion-emulator-issue-1` eröffnet;
PR #2 zuerst integrieren, anschließend den Folge-PR auf `main` umstellen.
Keine automatische Schließung von #3 vor Hardwareabnahme.

## Freigabe und Auslieferung

Der Benutzer hat die Freigabe für den GitHub-Push erteilt. Veröffentlichung über
Branch `feature/merlin-startcheck-issue-3` in `cschog/mvMedienregie` mit Entwurfs-PR
gegen `feature/companion-emulator-issue-1`; keine Integration in den Hauptbranch.
Issue #3 bleibt bis zur Hardwareabnahme offen. Lokales App-ZIP und Plan unter
`output/` sind verfügbar; App-ZIP nach Entpacken erneut erfolgreich mit
`codesign --verify --strict` geprüft.

## Ergänzung 0.3.1: Kabelliste in der Vorschau

Die bisher nur im PDF sichtbare zweite Seite ist jetzt direkt im Reiter
Übersichtsplan über die Seitenauswahl erreichbar: Seite 1 Übersichtsplan,
Seite 2 Geräte und Kabelliste. Vorschau und PDF verwenden dieselben Seiten;
Erweiterungen mit zusätzlichen Materialseiten bleiben unterstützt.
Alle 19 Swift-Tests einschließlich Prüfung sämtlicher Kabelkennungen und
-beschriftungen auf PDF-Seite 2 erfolgreich. Die zweite Seite wurde erneut
als Bild gerendert und visuell geprüft.
Die Aktualisierung auf 0.3.1 wurde auf Merlin installiert; Seitenauswahl und
Anzeige der zweiten Seite wurden in der installierten App visuell bestätigt.
Die vorherige App und Einstellungen wurden lokal gesichert.

## Ergänzung 0.3.2: PDF mit aktuellen Checks direkt aus der App

Unter MV-Checkliste → Export → PDF mit aktuellen Checks wird nach Auswahl des
Speicherorts eine neue lesende Diagnose durchgeführt. Die PDF übernimmt den
aktuellen Durchlauf mit manuellen Bestätigungen und Zeitstempeln, optionalen
Punkten und eigenen Anweisungen. Technische Statuswerte und Prüfzeitpunkt bleiben
klar von den manuellen Funktionstests getrennt. Exportierte Kästchen und
Bemerkungsfelder sind interaktiv; Änderungen in der PDF synchronisieren nicht
zurück in die App. Lange Anweisungen erzeugen weitere Seiten.

Laufende/doppelte Exportanfragen und Profil-/Port-/Durchlaufwechsel während der
Prüfung verhindern das Speichern veralteter Ergebnisse. Auch ein Wechsel zum
alten Profilwert zurück wird anhand einer Prüfungsrevision erkannt. Der
Speicherdialog wird nach Ende der Menüverarbeitung als Fenster-Sheet geöffnet;
der Ablauf wurde im Vollbildmodus erfolgreich geprüft.

Die Ausgabe verwendet native AppKit-/PDFKit-Funktionen. PDFKit kann bei neu
erstellten Widgets die kanonische AcroForm-Struktur auslassen. PDFFormRegistry
registriert deshalb dieselben Widgets als indirekte Felder im Katalog und in
den Seiten. Die Ergänzung ist auf frisch erzeugte eigene PDFKit-Dateien mit
klassischer XRef-Tabelle begrenzt; fremde PDFs werden damit nicht importiert.
Vorhandene korrekte Formularregistrierung bleibt unverändert. Kein zusätzlicher
Laufzeitdienst und keine Python-Abhängigkeit in der installierten App.

Prüfung: 25 Swift-Tests und 45 bestehende Linux-Tests erfolgreich. Bestätigungen,
Unicode-Eingaben, Speicherung/Wiederöffnung, kanonischer Formularbaum,
Nachpagination, neue Diagnosen und Ablehnung veralteter Ergebnisse geprüft.
Nativer Build und lokale Signaturprüfung erfolgreich; Version 0.3.2 installiert.
Der vollständige Export wurde über das Menü der installierten App durchgeführt.
Die fünf ausgegebenen Seiten wurden visuell geprüft. Ein unabhängiger PDF-Leser
bestätigt 24 Checkboxen und acht Textfelder, übereinstimmende Feld-/Widget-Werte,
On-/Off-Erscheinungsbilder sowie korrektes Ausfüllen und Speichern.

Hardware-/Teams-Abnahmepunkte aus dem ursprünglichen Protokoll bleiben offen;
der PDF-Export führt keine Mute-, Routing- oder Verbindungsänderungen aus.

## Ergänzung 0.3.3: Versionsnummer im Kopfbereich

Die installierte Versionsnummer steht dauerhaft neben dem App-Titel. Sie wird
zur Laufzeit aus CFBundleShortVersionString gelesen, damit Anzeige und App-Build
übereinstimmen. Version 0.3.3 gebaut, Signatur geprüft und auf Merlin installiert;
die Anzeige wurde in der laufenden App visuell bestätigt. Bestehende 25 Swift-
Tests erfolgreich; für diese reine Anzeigeänderung wurden keine neuen Tests
angelegt. Profil und Checklisten-Durchlauf bleiben erhalten.
