import Foundation
import AppKit
import CoreAudio
import CoreGraphics
import IOBluetooth

enum CheckStatus: String {
    case checked = "Automatisch überprüft", failed = "Fehler", manual = "Nicht prüfbar · manuell kontrollieren", notChecked = "Nicht geprüft"
}
struct Diagnostic: Identifiable, Equatable {
    let id: String
    let title: String
    let status: CheckStatus
    let detail: String
}
struct AudioDeviceInfo: Equatable {
    let name: String
    let input: Bool
    let output: Bool
    let usb: Bool
}
struct AppObservation {
    let installed: Bool
    let running: Bool
}
struct MerlinSnapshot {
    var apps: [String: AppObservation] = [:]
    var audio: [AudioDeviceInfo]? = nil
    var connectedBluetooth: [String]? = nil
    var externalDisplays: Int? = nil
    var wifi = false
    var companionPort: Bool? = nil
    var atem: Bool? = nil
    var muteDeckPort: Bool? = nil
}
enum MerlinDiagnostics {
    static let apps: [(String, String)] = [("companion", "Bitfocus Companion"), ("listener", "Bitfocus Listener"),
        ("teams", "Microsoft Teams"), ("obs", "OBS Studio"), ("ladiocast", "LadioCast"), ("mutedeck", "MuteDeck")]
    static func evaluate(_ snapshot: MerlinSnapshot, profile: MerlinProfile) -> [Diagnostic] {
        var result: [Diagnostic] = apps.map { key, title in
            let app = snapshot.apps[key]
            return Diagnostic(id: key, title: title,
                              status: app == nil ? .notChecked : app!.running ? .checked : .failed,
                              detail: app == nil ? "Noch nicht geprüft." : app!.running
                                ? "App läuft. Einstellungen, Meeting- und Companion-Modulstatus separat prüfen."
                                : app!.installed ? "Installiert, nicht gestartet. Bei Bedarf über Öffnen starten."
                                : "Am konfigurierten Pfad nicht gefunden. App-Pfad im Profil prüfen.")
        }
        func add(_ id: String, _ title: String, _ value: Bool?, _ yes: String, _ no: String) {
            result.append(.init(id: id, title: title, status: value == nil ? .manual : value! ? .checked : .failed,
                                detail: value == nil ? "Nicht zuverlässig abfragbar; manuell kontrollieren." : value! ? yes : no))
        }
        let bh = profile.blackHoleName.trimmingCharacters(in: .whitespacesAndNewlines)
        add("blackhole", "BlackHole-Audiogerät", bh.isEmpty ? nil : snapshot.audio.map { $0.contains { $0.name == bh && $0.output } },
            "\(bh) als Ausgabe verfügbar. Teams-Auswahl manuell prüfen.", "\(bh) nicht als Ausgabe gefunden. Installation/Gerätenamen prüfen.")
        let mic = profile.usbMicrophoneName.trimmingCharacters(in: .whitespacesAndNewlines)
        add("usbMic", "USB-Funkmikrofoneingang", mic.isEmpty ? nil : snapshot.audio.map { $0.contains { $0.name == mic && $0.input && $0.usb } },
            "\(mic) als USB-Eingang erkannt. Teams-Auswahl und Sprachtest bleiben erforderlich.", "Konfigurierter USB-Eingang nicht erkannt. Empfänger/Kabel und exakten Gerätenamen prüfen.")
        let speaker = profile.speakerName.trimmingCharacters(in: .whitespacesAndNewlines)
        add("jbl", "JBL Bluetooth verbunden", speaker.isEmpty ? nil : snapshot.connectedBluetooth.map { $0.contains(speaker) },
            "\(speaker) meldet Bluetooth-Verbindung. LadioCast-Ausgang und hörbaren Ton prüfen.", "\(speaker) nicht als verbunden gemeldet. Bluetooth-Einstellungen öffnen und Verbindung prüfen.")
        add("display", "Externer Bildschirm", snapshot.externalDisplays.map { $0 > 0 },
            "Externer Bildschirm erkannt. HDMI-Beamer und OBS-Programmprojektor manuell identifizieren.", "Kein aktiver externer Bildschirm erkannt. HDMI/Adapter/Beamer prüfen.")
        add("wifi", "WLAN mit IPv4", snapshot.wifi, "Aktive WLAN-IPv4 vorhanden. Im QR-Reiter richtige Schnittstelle wählen.", "Keine aktive WLAN-IPv4 erkannt. WLAN-Verbindung prüfen.")
        add("companionPort", "Companion TCP-Port", snapshot.companionPort, "Lokaler TCP-Port antwortet; keine Aussage über Module oder Emulator.", "Companion-Port antwortet nicht. Companion und Port-Einstellung prüfen.")
        add("atem", "ATEM-Adresse (ICMP)", snapshot.atem, "Adresse antwortet auf Ping. Dies bestätigt weder Gerätetyp noch ATEM-Protokoll/Companion-Connection.", "Kein Ping-Antwortsignal. Ethernet, ATEM-Adresse und Firewall prüfen; ICMP kann blockiert sein.")
        add("mutedeckPort", "MuteDeck TCP-Port", snapshot.muteDeckPort, "TCP-Endpunkt erreichbar. Kein Nachweis einer WebSocket-/Companion-Verbindung oder Teams-Erkennung.", "TCP-Endpunkt nicht erreichbar. MuteDeck-Adresse/Port prüfen; bei Listener optional.")
        let active = profile.microphoneControl == .listener ? "listener" : "mutedeck"
        let appReady = snapshot.apps[active].map { $0.running }
        let ready: Bool? = profile.microphoneControl == .listener ? appReady
            : (appReady == nil || snapshot.muteDeckPort == nil ? nil : appReady! && snapshot.muteDeckPort!)
        add("micControl", "Gewählt: \(profile.microphoneControl.rawValue)", ready,
            "Prozess" + (active == "mutedeck" ? " und TCP-Port" : "") + " geprüft. Connection, Teams-Erkennung und Mikrofonfeedback zwingend manuell testen.",
            "Gewählte Mikrofonsteuerung nicht verfügbar. App/Connection prüfen oder Variante bewusst im Profil wechseln.")
        for (id, title, detail) in [
            ("routingState", "LadioCast-Routing / Saalton", "Keine verifizierte Steuerungs-/Statusschnittstelle. Eingang 1 BlackHole, Haupt aktiv, Ausgang JBL und tatsächlichen Mute-/Pegelzustand in LadioCast prüfen. Saalton wird hier nicht gesteuert."),
            ("obsState", "OBS Virtual Camera / Programmprojektor", "Ohne konfigurierte OBS-API nicht abfragbar. In OBS virtuelle Kamera und Programmprojektor am HDMI-Beamer prüfen; in Teams Vorschau kontrollieren."),
            ("meetingState", "Teams-Mikrofon / MuteDeck-Erkennung / Module", "Teams-Eingang und Mikrofonstatus separat prüfen. MuteDeck: Teams erkannt, passende Sprache/Berechtigungen, Companion-Connection und Live-Feedback testen. Listener: Connection grün, Cmd+Shift+M für Microsoft Teams. Keine doppelte Aktion.")
        ] { result.append(.init(id: id, title: title, status: .manual, detail: detail)) }
        return result
    }
}

enum NativeInventory {
    static func audioDevices() -> [AudioDeviceInfo]? {
        var address = AudioObjectPropertyAddress(mSelector: kAudioHardwarePropertyDevices,
                                                 mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain)
        var size: UInt32 = 0
        guard AudioObjectGetPropertyDataSize(AudioObjectID(kAudioObjectSystemObject), &address, 0, nil, &size) == noErr else { return nil }
        var devices = [AudioDeviceID](repeating: 0, count: Int(size) / MemoryLayout<AudioDeviceID>.size)
        guard AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &address, 0, nil, &size, &devices) == noErr else { return nil }
        return devices.compactMap { device in
            var nameAddress = AudioObjectPropertyAddress(mSelector: kAudioObjectPropertyName, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain)
            var name: CFString = "" as CFString
            var nameSize = UInt32(MemoryLayout<CFString>.size)
            let nameResult = withUnsafeMutablePointer(to: &name) { pointer in
                AudioObjectGetPropertyData(device, &nameAddress, 0, nil, &nameSize, UnsafeMutableRawPointer(pointer))
            }
            guard nameResult == noErr else { return nil }
            func hasStreams(_ scope: AudioObjectPropertyScope) -> Bool {
                var streamAddress = AudioObjectPropertyAddress(mSelector: kAudioDevicePropertyStreams, mScope: scope, mElement: kAudioObjectPropertyElementMain)
                var bytes: UInt32 = 0
                return AudioObjectGetPropertyDataSize(device, &streamAddress, 0, nil, &bytes) == noErr && bytes > 0
            }
            var transportAddress = AudioObjectPropertyAddress(mSelector: kAudioDevicePropertyTransportType, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain)
            var transport: UInt32 = 0; var bytes = UInt32(MemoryLayout<UInt32>.size)
            let knownTransport = AudioObjectGetPropertyData(device, &transportAddress, 0, nil, &bytes, &transport) == noErr
            return AudioDeviceInfo(name: name as String, input: hasStreams(kAudioDevicePropertyScopeInput),
                                   output: hasStreams(kAudioDevicePropertyScopeOutput), usb: knownTransport && transport == kAudioDeviceTransportTypeUSB)
        }
    }
    static func bluetoothNames() -> [String]? {
        guard let devices = IOBluetoothDevice.pairedDevices() as? [IOBluetoothDevice] else { return nil }
        return devices.filter { $0.isConnected() }.compactMap { $0.name }
    }
    static func displayCount() -> Int? {
        var count: UInt32 = 0
        guard CGGetOnlineDisplayList(0, nil, &count) == .success else { return nil }
        var displays = [CGDirectDisplayID](repeating: 0, count: Int(count))
        guard CGGetOnlineDisplayList(count, &displays, &count) == .success else { return nil }
        return displays.prefix(Int(count)).filter { CGDisplayIsBuiltin($0) == 0 && CGDisplayIsActive($0) != 0 }.count
    }
    static func validHost(_ host: String) -> Bool {
        !host.isEmpty && host.count <= 253 && !host.hasPrefix("-")
            && host.allSatisfy { $0.isASCII && ($0.isLetter || $0.isNumber || $0 == "." || $0 == "-" || $0 == ":") }
    }
    // Bounded child process. No shell, no config writes, no stderr pipe deadlock.
    static func ping(_ host: String) -> Bool? {
        guard validHost(host) else { return nil }
        let process = Process(); process.executableURL = URL(fileURLWithPath: "/sbin/ping")
        process.arguments = ["-n", "-c", "1", "-W", "1000", host]
        process.standardOutput = FileHandle.nullDevice; process.standardError = FileHandle.nullDevice
        do { try process.run() } catch { return nil }
        let end = Date().addingTimeInterval(3)
        while process.isRunning && Date() < end { Thread.sleep(forTimeInterval: 0.02) }
        if process.isRunning { process.terminate(); return false }
        return process.terminationStatus == 0
    }
    static func snapshot(profile: MerlinProfile, companionPort: Int?, apps: [String: AppObservation]) -> MerlinSnapshot {
        var s = MerlinSnapshot(); s.apps = apps
        s.audio = audioDevices(); s.connectedBluetooth = bluetoothNames(); s.externalDisplays = displayCount()
        s.wifi = NetworkReader.addresses().contains { NetworkReader.isWifi($0.name) }
        s.companionPort = companionPort.map { NetworkReader.canConnect("127.0.0.1", port: $0) }
        s.atem = ping(profile.atemHost)
        if validHost(profile.muteDeckHost), let port = Int(profile.muteDeckPort), (1...65535).contains(port) {
            s.muteDeckPort = NetworkReader.canConnect(profile.muteDeckHost, port: port)
        }
        return s
    }
}
