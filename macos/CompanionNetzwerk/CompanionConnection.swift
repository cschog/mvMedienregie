import Foundation

enum ControlMode: String, CaseIterable, Identifiable {
    case tablet = "Tablet"
    case emulator = "Emulator"
    var id: String { rawValue }
}

enum ControlAddressError: LocalizedError {
    case port, missingEmulator, invalidAddress

    var errorDescription: String? {
        switch self {
        case .port: return "Bitte einen Port zwischen 1 und 65535 eingeben."
        case .missingEmulator:
            return "Emulator-Adresse fehlt. In Companion unter Surfaces den Emulator öffnen und die Browser-Adresse hier einfügen."
        case .invalidAddress:
            return "Ungültige Adresse. Eine vollständige HTTP(S)-URL oder einen Pfad ab / eingeben; keine Surface-ID."
        }
    }
}

enum ControlAddress {
    static func make(host: String, portText: String, mode: ControlMode,
                     tabletPath: String, emulatorAddress: String) throws -> URL {
        guard let port = Int(portText), (1...65535).contains(port) else {
            throw ControlAddressError.port
        }
        var text = (mode == .tablet ? tabletPath : emulatorAddress)
            .trimmingCharacters(in: .whitespacesAndNewlines)
        if text.isEmpty {
            if mode == .emulator { throw ControlAddressError.missingEmulator }
            throw ControlAddressError.invalidAddress
        }
        // Keep support for legacy tablet paths without a leading slash.
        if mode == .tablet && !text.hasPrefix("/") && !text.contains(":") {
            text = "/" + text
        }
        guard !text.contains(where: { $0.isWhitespace || $0.isNewline }),
              !text.contains("\\"),
              let parsed = URLComponents(string: text) else {
            throw ControlAddressError.invalidAddress
        }
        var components = parsed
        if text.hasPrefix("/") && !text.hasPrefix("//") {
            components.scheme = "http"
        } else {
            guard ["http", "https"].contains(components.scheme?.lowercased() ?? ""),
                  let originalHost = components.host, !originalHost.isEmpty,
                  components.user == nil, components.password == nil,
                  components.port.map({ (1...65535).contains($0) }) ?? true else {
                throw ControlAddressError.invalidAddress
            }
        }
        let route = components.path.trimmingCharacters(in: CharacterSet(charactersIn: "/")).lowercased()
        guard !["", "admin", "connections", "buttons", "surfaces", "triggers", "settings", "emulator"].contains(route) else {
            throw ControlAddressError.invalidAddress
        }
        components.host = host
        components.port = port
        guard let url = components.url else { throw ControlAddressError.invalidAddress }
        return url
    }
}

enum WebCheck: Equatable {
    case reachable, httpError(Int), unavailable

    var message: String {
        switch self {
        case .reachable:
            return "Ausgewählte Webadresse erreichbar (HTTP). Emulator und Tasten im Browser prüfen."
        case .httpError(let code): return "Ausgewählte Webadresse meldet HTTP \(code). Adresse in Companion prüfen."
        case .unavailable: return "Ausgewählte Webadresse nicht erreichbar. Companion, Port und GUI Interface prüfen."
        }
    }

    static func check(_ url: URL, session: URLSession = .shared) async -> WebCheck {
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData,
                                 timeoutInterval: 3)
        request.httpMethod = "GET"
        do {
            let (_, response) = try await session.data(for: request)
            guard let http = response as? HTTPURLResponse else { return .unavailable }
            return (200...299).contains(http.statusCode) ? .reachable : .httpError(http.statusCode)
        } catch { return .unavailable }
    }
}


// Keep an explicit selection; initially prefer Wi-Fi over the isolated ATEM LAN.
enum NetworkSelection {
    static func choose(_ addresses: [NetworkAddress], previousID: String,
                       preferredInterface: String?, wifiInterfaces: Set<String>, defaultInterface: String) -> NetworkAddress? {
        addresses.first { $0.id == previousID }
            ?? addresses.first { $0.name == preferredInterface }
            ?? addresses.first { wifiInterfaces.contains($0.name) }
            ?? addresses.first { $0.name == defaultInterface }
            ?? addresses.first
    }
}
