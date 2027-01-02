import Foundation

enum MicrophoneControl: String, Codable, CaseIterable, Identifiable {
    case listener = "Bitfocus Listener", muteDeck = "MuteDeck"
    var id: String { rawValue }
}
struct MerlinProfile: Codable, Equatable {
    var microphoneControl: MicrophoneControl = .listener
    var atemHost = "192.168.10.20"
    var blackHoleName = "BlackHole 2ch"
    var speakerName = "JBL Charge 6"
    var usbMicrophoneName = "" // Configure from the real receiver; never guess.
    var muteDeckHost = "localhost"
    var muteDeckPort = "3492"
    var appPaths: [String: String] = [
        "companion": "/Applications/Companion.app", "listener": "/Applications/Bitfocus Listener.app",
        "teams": "/Applications/Microsoft Teams.app", "obs": "/Applications/OBS.app",
        "ladiocast": "/Applications/Ladiocast.app", "mutedeck": "/Applications/MuteDeck/MuteDeck.app"
    ]
}
struct ChecklistItem: Identifiable {
    let id: String
    let category: String
    let title: String
    let help: String
    let checks: [String]
    static let all: [ChecklistItem] = [
        .init(id: "power", category: "A · Geräte und Strom", title: "Geräte, Strom und Adapter anschließen", help: "Merlin, ATEM Mini Pro, Kameras, Frodo, Beamer sowie USB-C-/HDMI-Adapter und Netzteile kontrollieren.", checks: []),
        .init(id: "receiver", category: "A · Geräte und Strom", title: "USB-Funkmikrofon-Empfänger direkt an Merlin", help: "USB-Empfänger und Batterien prüfen. Den erkannten Eingangsnamen im Profil hinterlegen; kein ATEM- oder internes MacBook-Mikrofon als Ersatz.", checks: ["usbMic"]),
        .init(id: "speaker", category: "A · Geräte und Strom", title: "JBL einschalten, laden und per Bluetooth verbinden", help: "Ladestand/Stromversorgung manuell prüfen. Bluetooth-Verbindung wird separat gelesen.", checks: ["jbl"]),
        .init(id: "wifi", category: "B · Netzwerk und ATEM", title: "Merlin mit vorhandenem WLAN verbinden", help: "Kein zusätzlicher 5G-Router. Im Netzwerk-Reiter die WLAN-Schnittstelle für das iPad verwenden.", checks: ["wifi"]),
        .init(id: "atem", category: "B · Netzwerk und ATEM", title: "ATEM-Ethernet, Companion-Connection und Quellen prüfen", help: "Kamera 1/2 und Frodo als Quellen kontrollieren; HDMI-Belegung vor Ort bestätigen. Ping beweist keine Companion-Verbindung.", checks: ["atem"]),
        .init(id: "ipadNetwork", category: "B · Netzwerk und ATEM", title: "iPad im erreichbaren WLAN", help: "Gleiche erreichbare Netzwerkverbindung; Client-Isolation und Firewall bei Bedarf prüfen.", checks: []),
        .init(id: "obsSource", category: "C · Video und Beamer", title: "OBS: ATEM-USB-Video zeigt korrektes Bild", help: "ATEM per USB an Merlin. In OBS Quelle und Livebild kontrollieren.", checks: ["obs"]),
        .init(id: "scenes", category: "C · Video und Beamer", title: "Szenen, Grafiken und Companion-Umschaltung testen", help: "Begrüßung, Agenda, Pause, Abschluss sowie Kameras/Frodo prüfen.", checks: ["companion", "companionPort"]),
        .init(id: "projector", category: "C · Video und Beamer", title: "OBS-Programm-Vollbildprojektor auf HDMI-Beamer", help: "Am Beamer das tatsächliche Programmbild und den richtigen Bildschirm kontrollieren. Ein externer Bildschirm allein beweist keinen Beamer.", checks: ["display"]),
        .init(id: "virtualCamera", category: "C · Video und Beamer", title: "OBS Virtual Camera starten und in Teams auswählen", help: "Teams-Kamera = OBS Virtual Camera. Vorschau prüfen; nicht direkt ATEM wählen.", checks: ["obs", "teams"]),
        .init(id: "blackhole", category: "D · Audio", title: "Teams-Lautsprecher = BlackHole 2ch", help: "Teams-Geräteeinstellung ausdrücklich kontrollieren. Verfügbares BlackHole beweist kein Routing.", checks: ["blackhole", "teams"]),
        .init(id: "routing", category: "D · Audio", title: "LadioCast: BlackHole → Haupt → JBL; Ton gehört", help: "Eingang 1 BlackHole 2ch; Routing Haupt aktiv; Hauptausgang JBL. Leisen Ton aus der laufenden Teams-Verbindung hören.", checks: ["ladiocast", "jbl"]),
        .init(id: "teamsMic", category: "D · Audio", title: "Teams-Mikrofon = USB-Funkmikrofon; Sprache verständlich", help: "Geräteauswahl und Pegel per Testaufnahme/Testteilnehmer prüfen, nicht MacBook-internes Mikrofon.", checks: ["usbMic", "teams"]),
        .init(id: "hall", category: "D · Audio", title: "Saal-Ton AN/AUS und lauter/leiser in LadioCast testen", help: "Nur LadioCast hinter BlackHole regeln. Steuerung derzeit manuell; keine verifizierte Automationsschnittstelle. Niemals macOS-/Teams-Ausgabe als Ersatz stummschalten.", checks: ["ladiocast"]),
        .init(id: "independent", category: "D · Audio", title: "Saal AUS + Teams-Mikro AN: keine Audio-Rückfrage", help: "Unabhängigkeit in laufender Teams-Sitzung testen. Bei „Audio aktivieren?“ Teams-Ausgabe BlackHole und LadioCast-Routing kontrollieren.", checks: ["teams", "ladiocast"]),
        .init(id: "companion", category: "E · Companion und iPad", title: "Companion und ATEM-Connection grün; Feedback prüfen", help: "Connections und tatsächliche Tasten prüfen; ein offener HTTP-Port bestätigt keine Module.", checks: ["companion", "companionPort"]),
        .init(id: "micControl", category: "E · Companion und iPad", title: "Gewählte Mikrofonsteuerung und Connection testen", help: "Variante im Profil festlegen: MuteDeck ODER Listener. Bei MuteDeck Teams-Erkennung, Berechtigungen, Oberflächensprache und Live-Feedback prüfen; kein System-Mute-Fallback. Beim Listener Cmd+Shift+M für Prozess Microsoft Teams und grüne Connection prüfen.", checks: ["micControl"]),
        .init(id: "micButtons", category: "E · Companion und iPad", title: "Micros AN/AUS mit echtem Teams-Status testen", help: "Tasten 1/3/1 und 1/3/2, rote/grüne Rückmeldung, keine Warndreiecke. Listener-Shortcut ist Toggle und beweist kein idempotentes AN/AUS. Bei MuteDeck explizite Mute/Unmute-Aktionen nach lokalem Test bevorzugen. Niemals beide Varianten gleichzeitig auslösen.", checks: ["micControl", "companion", "companionPort"]),
        .init(id: "emulator", category: "E · Companion und iPad", title: "Emulator/Tablet und QR mit Merlin-WLAN-IP prüfen", help: "In Companion Surfaces → Open Emulator; tatsächliche Browser-URL übernehmen. Kein Admin-Link, keine erfundene Emulator-ID.", checks: ["wifi", "companion", "companionPort"]),
        .init(id: "ipadTest", category: "E · Companion und iPad", title: "QR-Scan, Tastendruck und Rückmeldung am iPad testen", help: "Direkte Bedienansicht öffnen, Tasten und Seitenwechsel praktisch testen.", checks: []),
        .init(id: "participant", category: "F · Endkontrolle", title: "Testteilnehmer: Sprache, OBS-Bild und Saalton bestätigen", help: "Keine Rückkopplung, verständliche Funkmikrofone, korrektes OBS-Bild, JBL kontrollierbar.", checks: []),
        .init(id: "startScene", category: "F · Endkontrolle", title: "Startgrafik und Startszene am Beamer kontrollieren", help: "ATEM, OBS und Teams in gewünschter Ausgangsszene.", checks: []),
        .init(id: "keepAlive", category: "F · Endkontrolle", title: "Apps aktiv, Netzstrom und Ruhezustand prüfen", help: "Companion, gewählte Mikrofonsteuerung, LadioCast und OBS aktiv lassen. Netzteil, Display-/Ruhezustand vor Ort kontrollieren.", checks: ["obs", "teams", "companion", "companionPort", "ladiocast", "micControl"]),
        .init(id: "ready", category: "F · Endkontrolle", title: "Abschließenden Check durchführen: MV startklar", help: "Unmittelbar vor Beginn alle Pflichtpunkte und aktuellen Diagnosen prüfen, dann manuell bestätigen.", checks: [])
    ]
    static var categories: [String] { all.reduce(into: []) { if !$0.contains($1.category) { $0.append($1.category) } } }
}
struct ChecklistRun: Codable, Equatable {
    var id = UUID()
    var createdAt = Date()
    var eventName = ""
    var confirmations: [String: Date] = [:]
    var optionalItems: Set<String> = []
    var customInstructions: [String: String] = [:]
    func required(_ item: ChecklistItem) -> Bool { item.category.hasPrefix("F") || !optionalItems.contains(item.id) }
    var pending: Int { ChecklistItem.all.filter { required($0) && confirmations[$0.id] == nil }.count }
    func outstanding(_ checks: [Diagnostic]) -> Int {
        ChecklistItem.all.filter { item in
            guard required(item) else { return false }
            return confirmations[item.id] == nil || item.checks.contains { key in
                guard let check = checks.first(where: { $0.id == key }) else { return true }
                return check.status == .failed || check.status == .notChecked
            }
        }.count
    }
}
struct MerlinState: Codable {
    var version = 1
    var profile = MerlinProfile()
    var run = ChecklistRun()
    var plan = WiringPlan.example
}
struct MerlinStorage {
    let url: URL
    static var local: MerlinStorage {
        let root = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        return .init(url: root.appendingPathComponent("CompanionNetzwerk/merlin.json"))
    }
    func load() throws -> MerlinState {
        guard FileManager.default.fileExists(atPath: url.path) else { return MerlinState() }
        let state = try JSONDecoder().decode(MerlinState.self, from: Data(contentsOf: url))
        guard state.version == 1 else { throw CocoaError(.coderReadCorrupt) }
        try state.plan.validate()
        return state
    }
    func save(_ state: MerlinState) throws {
        try state.plan.validate()
        try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        let encoder = JSONEncoder(); encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        try encoder.encode(state).write(to: url, options: .atomic)
        try FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: url.path)
    }
}
