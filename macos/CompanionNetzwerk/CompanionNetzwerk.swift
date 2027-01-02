import SwiftUI
import AppKit
import CoreImage.CIFilterBuiltins
import CoreWLAN
import Darwin
import Network

// Companion Netzwerk: read-only local-network information for iPad access.
// No WLAN credentials, no network configuration changes, no web services.

struct NetworkAddress: Identifiable, Hashable {
    let name: String
    let ip: String
    var id: String { "\(name)-\(ip)" }
}

enum NetworkReader {
    static func command(_ executable: String, _ arguments: [String]) -> String {
        let process = Process()
        process.executableURL = URL(fileURLWithPath: executable)
        process.arguments = arguments
        let output = Pipe()
        process.standardOutput = output
        process.standardError = Pipe()
        do {
            try process.run()
            let data = output.fileHandleForReading.readDataToEndOfFile()
            process.waitUntilExit()
            return process.terminationStatus == 0
                ? (String(data: data, encoding: .utf8) ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
                : ""
        } catch {
            return ""
        }
    }

    static func addresses() -> [NetworkAddress] {
        var head: UnsafeMutablePointer<ifaddrs>?
        guard getifaddrs(&head) == 0 else { return [] }
        defer { freeifaddrs(head) }
        var result: [NetworkAddress] = []
        var cursor = head
        while let current = cursor {
            let item = current.pointee
            defer { cursor = item.ifa_next }
            guard let raw = item.ifa_addr,
                  raw.pointee.sa_family == UInt8(AF_INET),
                  item.ifa_flags & UInt32(IFF_UP) != 0,
                  item.ifa_flags & UInt32(IFF_LOOPBACK) == 0 else { continue }
            let name = String(cString: item.ifa_name)
            // Real network adapters: Wi-Fi and Ethernet/USB/Thunderbolt.
            guard name.hasPrefix("en") else { continue }
            let addr = UnsafeRawPointer(raw).assumingMemoryBound(to: sockaddr_in.self).pointee
            var ipv4 = addr.sin_addr
            var buffer = [CChar](repeating: 0, count: Int(INET_ADDRSTRLEN))
            guard inet_ntop(AF_INET, &ipv4, &buffer, socklen_t(INET_ADDRSTRLEN)) != nil else { continue }
            let ip = String(cString: buffer)
            if !ip.hasPrefix("169.254.") {
                result.append(NetworkAddress(name: name, ip: ip))
            }
        }
        return result.sorted { ($0.name, $0.ip) < ($1.name, $1.ip) }
    }

    static func defaultRoute() -> (name: String, gateway: String) {
        let output = command("/sbin/route", ["-n", "get", "default"])
        func field(_ key: String) -> String {
            for line in output.split(separator: "\n") {
                let trimmed = line.trimmingCharacters(in: .whitespaces)
                if trimmed.hasPrefix(key + ":") {
                    return String(trimmed.dropFirst(key.count + 1)).trimmingCharacters(in: .whitespaces)
                }
            }
            return ""
        }
        return (field("interface"), field("gateway"))
    }

    static func ssid(for name: String) -> String? {
        // On recent macOS releases the OS may hide this without Location permission.
        CWWiFiClient.shared().interface(withName: name)?.ssid()
    }

    static func isWifi(_ name: String) -> Bool {
        CWWiFiClient.shared().interface(withName: name) != nil
    }

    static func canConnect(_ host: String, port: Int) -> Bool {
        // /usr/bin/nc is shipped with macOS; -G limits connect time.
        let process = Process()
        process.executableURL = URL(fileURLWithPath: "/usr/bin/nc")
        process.arguments = ["-z", "-G", "1", "-w", "1", host, String(port)]
        process.standardOutput = Pipe()
        process.standardError = Pipe()
        do {
            try process.run()
            process.waitUntilExit()
            return process.terminationStatus == 0
        } catch {
            return false
        }
    }
}

enum QRCode {
    static func image(_ text: String) -> NSImage? {
        let filter = CIFilter.qrCodeGenerator()
        filter.message = Data(text.utf8)
        filter.correctionLevel = "M"
        guard let output = filter.outputImage else { return nil }
        let scaled = output.transformed(by: CGAffineTransform(scaleX: 9, y: 9))
        let context = CIContext(options: [.useSoftwareRenderer: true])
        guard let cgImage = context.createCGImage(scaled, from: scaled.extent) else { return nil }
        return NSImage(cgImage: cgImage, size: NSSize(width: cgImage.width, height: cgImage.height))
    }
}

final class NetworkModel: ObservableObject {
    @Published var addresses: [NetworkAddress] = []
    @Published var selectedID: String = ""
    @Published var gateway: String = ""
    @Published var defaultInterface: String = ""
    @Published var reachable: [String: Bool] = [:]
    @Published var localCompanion: Bool = false
    @Published var loading: Bool = false
    @Published var errorMessage: String = ""
    @Published var checkedAt: Date?
    @Published var portText: String = String(UserDefaults.standard.integer(forKey: "companionPort") == 0
                                             ? 8000 : UserDefaults.standard.integer(forKey: "companionPort"))
    @Published var pathText: String = UserDefaults.standard.string(forKey: "companionPath") ?? "/tablet"

    @Published var mode: ControlMode = ControlMode(rawValue: UserDefaults.standard.string(forKey: "companionMode") ?? "") ?? .tablet
    @Published var emulatorAddress: String = UserDefaults.standard.string(forKey: "companionEmulatorAddress") ?? ""
    @Published var webCheck: WebCheck?
    @Published var checkingURL = false
    private var webTask: Task<Void, Never>?
    private var webCheckID = UUID()
    private let monitor = NWPathMonitor()
    private(set) var checkedPort: Int = 8000

    init(monitorNetwork: Bool = true) {
        guard monitorNetwork else { return }
        monitor.pathUpdateHandler = { [weak self] _ in
            DispatchQueue.main.async { self?.refresh() }
        }
        monitor.start(queue: DispatchQueue(label: "CompanionNetworkMonitor"))
    }

    deinit { monitor.cancel(); webTask?.cancel() }

    var selected: NetworkAddress? {
        addresses.first(where: { $0.id == selectedID }) ?? addresses.first
    }

    var addressError: String? {
        do {
            _ = try ControlAddress.make(host: selected?.ip ?? "127.0.0.1", portText: portText,
                                        mode: mode, tabletPath: pathText, emulatorAddress: emulatorAddress)
            return nil
        } catch { return error.localizedDescription }
    }

    var controlURL: URL? {
        guard let address = selected else { return nil }
        return try? ControlAddress.make(host: address.ip, portText: portText, mode: mode,
                                       tabletPath: pathText, emulatorAddress: emulatorAddress)
    }

    func selectionChanged() {
        if let port = Int(portText), (1...65535).contains(port) {
            UserDefaults.standard.set(port, forKey: "companionPort")
        }
        if let selected = selected { UserDefaults.standard.set(selected.name, forKey: "companionPreferredInterface") }
        UserDefaults.standard.set(pathText, forKey: "companionPath")
        UserDefaults.standard.set(emulatorAddress, forKey: "companionEmulatorAddress")
        UserDefaults.standard.set(mode.rawValue, forKey: "companionMode")
        webTask?.cancel()
        let checkID = UUID()
        webCheckID = checkID
        webCheck = nil
        checkingURL = false
        guard let url = controlURL else { return }
        checkingURL = true
        webTask = Task { @MainActor [weak self] in
            // Debounce editing and discard checks for previous addresses, including A → B → A.
            do { try await Task.sleep(nanoseconds: 350_000_000) } catch { return }
            let result = await WebCheck.check(url)
            guard let self = self, !Task.isCancelled, self.webCheckID == checkID else { return }
            self.webCheck = result
            self.checkingURL = false
        }
    }

    func refresh() {
        guard let port = Int(portText), (1...65535).contains(port) else {
            errorMessage = "Bitte einen Port zwischen 1 und 65535 eingeben."
            return
        }
        guard !loading else { return }
        UserDefaults.standard.set(port, forKey: "companionPort")
        loading = true
        errorMessage = ""
        DispatchQueue.global(qos: .userInitiated).async {
            let addresses = NetworkReader.addresses()
            let route = NetworkReader.defaultRoute()
            let localhost = NetworkReader.canConnect("127.0.0.1", port: port)
            var checks: [String: Bool] = [:]
            for address in addresses {
                checks[address.id] = NetworkReader.canConnect(address.ip, port: port)
            }
            DispatchQueue.main.async {
                let oldSelection = self.selectedID
                let oldInterface = self.selected?.name
                self.addresses = addresses
                self.selectedID = NetworkSelection.choose(addresses, previousID: oldSelection,
                    preferredInterface: UserDefaults.standard.string(forKey: "companionPreferredInterface") ?? oldInterface,
                    wifiInterfaces: Set(addresses.filter { NetworkReader.isWifi($0.name) }.map(\.name)),
                    defaultInterface: route.name)?.id ?? ""
                self.defaultInterface = route.name
                self.gateway = route.gateway
                self.localCompanion = localhost
                self.reachable = checks
                self.checkedPort = port
                self.checkedAt = Date()
                self.loading = false
                self.selectionChanged()
            }
        }
    }

    func copyURL() {
        guard let url = controlURL else { return }
        UserDefaults.standard.set(pathText, forKey: "companionPath")
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(url.absoluteString, forType: .string)
    }

    func openURL() {
        guard let url = controlURL else { return }
        UserDefaults.standard.set(pathText, forKey: "companionPath")
        NSWorkspace.shared.open(url)
    }
}

struct ContentView: View {
    @StateObject private var model = NetworkModel()

    private var selectedReachable: Bool {
        guard let selected = model.selected else { return false }
        return Int(model.portText) == model.checkedPort && model.reachable[selected.id] == true
    }

    private func detailRow(_ title: String, _ value: String) -> some View {
        HStack(alignment: .top) {
            Text(title).foregroundColor(.secondary).frame(width: 130, alignment: .leading)
            Text(value).textSelection(.enabled)
            Spacer(minLength: 0)
        }
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HStack {
                    Image(systemName: "network").font(.title)
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Companion Netzwerk").font(.title2).bold()
                        Text("iPad-Steuerung an wechselnden Veranstaltungsorten")
                            .font(.subheadline).foregroundColor(.secondary)
                    }
                    Spacer()
                    Button("Aktualisieren") { model.refresh() }
                        .disabled(model.loading)
                }

                GroupBox("Netzwerk auf diesem Mac") {
                    VStack(alignment: .leading, spacing: 10) {
                        if model.addresses.isEmpty {
                            Text(model.loading ? "Netzwerke werden ermittelt …" :
                                 "Keine aktive LAN- oder WLAN-IPv4-Adresse gefunden.")
                                .foregroundColor(.secondary)
                        } else {
                            Picker("Schnittstelle", selection: $model.selectedID) {
                                ForEach(model.addresses) { address in
                                    Text("\(address.name) · \(address.ip)").tag(address.id)
                                }
                            }
                            if let address = model.selected {
                                detailRow("Verbindung", NetworkReader.isWifi(address.name) ? "WLAN" : "LAN / Ethernet")
                                detailRow("IP-Adresse", address.ip)
                                if NetworkReader.isWifi(address.name) {
                                    detailRow("WLAN-Name", NetworkReader.ssid(for: address.name)
                                              ?? "Von macOS nicht freigegeben")
                                }
                                detailRow("Gateway", address.name == model.defaultInterface
                                          ? (model.gateway.isEmpty ? "Nicht ermittelt" : model.gateway)
                                          : "Nur für Standardverbindung ermittelt")
                            }
                        }
                    }.frame(maxWidth: .infinity, alignment: .leading).padding(5)
                }

                GroupBox("Companion auf dem iPad") {
                    VStack(alignment: .leading, spacing: 12) {
                        HStack(spacing: 10) {
                            Text("Companion-Port")
                            TextField("8000", text: $model.portText)
                                .frame(width: 85)
                                .textFieldStyle(.roundedBorder)
                            Button("Prüfen") { model.refresh() }
                                .disabled(model.loading)
                        }
                        Picker("Ansicht", selection: $model.mode) {
                            ForEach(ControlMode.allCases) { mode in Text(mode.rawValue).tag(mode) }
                        }.pickerStyle(.segmented)
                        if model.mode == .tablet {
                            Text("Tablet-Pfad").font(.headline)
                            TextField("Tablet-Pfad", text: $model.pathText)
                                .textFieldStyle(.roundedBorder)
                        } else {
                            Text("Emulator-URL oder Pfad aus Companion").font(.headline)
                            TextField("Browser-Adresse des geöffneten Emulators einfügen", text: $model.emulatorAddress)
                                .textFieldStyle(.roundedBorder)
                            Text("Companion → Surfaces → Mediensteuerung → Open Emulator. Die vollständige Browser-Adresse kopieren; keine Surface-ID eingeben. Host und Port werden an die Netzwerkauswahl angepasst.")
                                .font(.caption).foregroundColor(.secondary)
                        }
                        if let error = model.addressError {
                            Text(error).foregroundColor(.red)
                        } else if model.controlURL != nil {
                            HStack(alignment: .top, spacing: 8) {
                                Image(systemName: model.webCheck == .reachable ? "checkmark.circle.fill" : "exclamationmark.triangle.fill")
                                    .foregroundColor(model.webCheck == .reachable ? .green : .orange)
                                Text(model.checkingURL ? "Ausgewählte Webadresse wird geprüft …" :
                                     model.webCheck?.message ?? "Webadresse noch nicht geprüft.")
                            }
                            if Int(model.portText) == model.checkedPort && !selectedReachable && model.localCompanion {
                                Text("Nur der lokale TCP-Port antwortet – GUI Interface und Firewall prüfen.")
                                    .foregroundColor(.orange)
                            }
                        }
                        if let url = model.controlURL {
                            Text(url.absoluteString)
                                .font(.system(.body, design: .monospaced))
                                .textSelection(.enabled)
                            HStack {
                                Button("Adresse kopieren") { model.copyURL() }
                                Button("Im Browser öffnen") { model.openURL() }
                            }
                            if let image = QRCode.image(url.absoluteString) {
                                HStack {
                                    Spacer()
                                    Image(nsImage: image)
                                        .interpolation(.none)
                                        .resizable()
                                        .frame(width: 235, height: 235)
                                        .accessibilityLabel("QR-Code für \(url.absoluteString)")
                                    Spacer()
                                }
                                Text("Mit der iPad-Kamera scannen und die Companion-Tasten öffnen.")
                                    .foregroundColor(.secondary)
                                    .frame(maxWidth: .infinity)
                            }
                        } else {
                            Text("QR-Code verfügbar, sobald eine Netzwerkschnittstelle und eine gültige Adresse ausgewählt sind.")
                                .foregroundColor(.secondary)
                        }
                    }.frame(maxWidth: .infinity, alignment: .leading).padding(5)
                }

                if !model.errorMessage.isEmpty {
                    Text(model.errorMessage).foregroundColor(.red)
                }
                Text("Das iPad muss die IP-Adresse dieses Macs erreichen können. Gäste-WLANs können Geräte voneinander trennen. In Companion bei »GUI Interface« die passende Netzwerkschnittstelle wählen. Es werden keine WLAN-Passwörter gelesen oder Einstellungen geändert.")
                    .font(.footnote).foregroundColor(.secondary)
                if let checked = model.checkedAt {
                    Text("Zuletzt geprüft: \(checked.formatted(date: .abbreviated, time: .standard))")
                        .font(.caption).foregroundColor(.secondary)
                }
            }
            .padding(22)
        }
        .frame(minWidth: 580, idealWidth: 650, minHeight: 610, idealHeight: 720)
        .onAppear { model.refresh() }
        .onChange(of: model.mode) { _ in model.selectionChanged() }
        .onChange(of: model.pathText) { _ in model.selectionChanged() }
        .onChange(of: model.emulatorAddress) { _ in model.selectionChanged() }
        .onChange(of: model.portText) { _ in model.selectionChanged() }
        .onChange(of: model.selectedID) { _ in model.selectionChanged() }
    }
}

#if !TESTING
@main
struct CompanionNetzwerkApp: App {
    var body: some Scene {
        WindowGroup {
            MerlinRootView()
        }
    }
}

#endif
