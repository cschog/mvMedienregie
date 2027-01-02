import Foundation
import AppKit
import PDFKit

struct PlanNode: Codable, Identifiable {
    var id: String
    var title: String
    var detail: String
    var material: String
    var x: Double
    var y: Double
    var width: Double = 180
    var height: Double = 88
    var kind: String = "video"
    var rect: NSRect { NSRect(x: x, y: y, width: width, height: height) }
}
struct PlanPoint: Codable { var x: Double; var y: Double; var point: NSPoint { NSPoint(x: x, y: y) } }
struct PlanLink: Codable, Identifiable {
    var id: String
    var from: String
    var to: String
    var label: String
    var kind: String
    var points: [PlanPoint] = []
    var labelPosition: PlanPoint? = nil
}
struct WiringPlan: Codable {
    var title: String
    var notes: String
    var nodes: [PlanNode]
    var links: [PlanLink]
    static let example = WiringPlan(title: "Mitgliederversammlung | Medienregie Merlin",
        notes: "HDMI-Belegung am ATEM vor Ort bestätigen. Teams-Ausgabe bleibt auf BlackHole. Saalton ausschließlich in LadioCast hinter BlackHole regeln. Mikrofonsteuerung und physischer USB-Eingang sind getrennte Prüfungen.",
        nodes: [
            .init(id: "G1", title: "Kamera 1", detail: "Sony ZV-E10", material: "Netzteil / Akkus, HDMI-Kabel", x: 30, y: 210, width: 155),
            .init(id: "G2", title: "Kamera 2", detail: "Sony ZV-E10", material: "Netzteil / Akkus, HDMI-Kabel", x: 215, y: 210, width: 155),
            .init(id: "G3", title: "ATEM Mini Pro", detail: "HDMI 1/2: Kameras\nHDMI 3: Frodo (prüfen)", material: "Netzteil, USB-C- und Ethernet-Kabel", x: 420, y: 185, width: 190, height: 125, kind: "usb"),
            .init(id: "G4", title: "Kontrollmonitor", detail: "Multiview / Programm", material: "Netzteil, HDMI-Kabel", x: 675, y: 205, width: 175),
            .init(id: "G5", title: "Merlin · MacBook Pro", detail: "OBS → Teams (Virtual Camera)\nCompanion / ATEM Control", material: "Netzteil, USB-C-Hub, USB-LAN/HDMI-Adapter", x: 920, y: 185, width: 280, height: 125, kind: "usb"),
            .init(id: "G6", title: "Frodo · Präsentation", detail: "PC2 / Mentimeter / Folien", material: "Netzteil, HDMI-Kabel", x: 30, y: 410, width: 220),
            .init(id: "G7", title: "Beamer", detail: "OBS Programm-Vollbild", material: "Netzkabel, HDMI an Merlin", x: 920, y: 355, width: 280),
            .init(id: "G8", title: "Funkmikrofone", detail: "USB-Empfänger an Merlin", material: "USB-Empfänger, Ladung / Batterien", x: 920, y: 495, width: 280, kind: "audio"),
            .init(id: "G10", title: "iPad", detail: "Companion Emulator / Web", material: "Ladegerät, vorhandenes WLAN", x: 675, y: 430, width: 175, kind: "wifi"),
            .init(id: "S1", title: "Teams-Lautsprecher", detail: "BlackHole 2ch", material: "Teams-Ausgabe bewusst auswählen", x: 30, y: 660, width: 240, height: 85, kind: "virtual"),
            .init(id: "S2", title: "LadioCast · Eingang 1", detail: "BlackHole, Routing Haupt", material: "Haupt aktiv; hörbaren Ton prüfen", x: 345, y: 660, width: 240, height: 85, kind: "virtual"),
            .init(id: "S3", title: "LadioCast · Hauptausgang", detail: "Saalton AN/AUS / Pegel", material: "Manuell in LadioCast; keine verifizierte Automation", x: 660, y: 660, width: 250, height: 85, kind: "virtual"),
            .init(id: "G11", title: "JBL Charge 6", detail: "Saal-Lautsprecher", material: "Bluetooth-Verbindung, Ladekabel", x: 985, y: 660, width: 230, height: 85, kind: "virtual")
        ], links: [
            .init(id: "V1", from: "G1", to: "G3", label: "HDMI 1", kind: "video", points: [.init(x: 107, y: 210), .init(x: 107, y: 155), .init(x: 485, y: 155), .init(x: 485, y: 185)]),
            .init(id: "V2", from: "G2", to: "G3", label: "HDMI 2", kind: "video", labelPosition: .init(x: 337, y: 318)),
            .init(id: "V3", from: "G3", to: "G4", label: "HDMI Out", kind: "video", labelPosition: .init(x: 735, y: 180)),
            .init(id: "V4", from: "G5", to: "G7", label: "HDMI", kind: "video", points: [.init(x: 1060, y: 310), .init(x: 1060, y: 355)], labelPosition: .init(x: 1110, y: 330)),
            .init(id: "V5", from: "G6", to: "G3", label: "Frodo HDMI → ATEM 3", kind: "video", points: [.init(x: 140, y: 410), .init(x: 140, y: 365), .init(x: 485, y: 365), .init(x: 485, y: 310)]),
            .init(id: "U1", from: "G3", to: "G5", label: "USB-C → OBS", kind: "usb", points: [.init(x: 610, y: 280), .init(x: 645, y: 280), .init(x: 645, y: 330), .init(x: 945, y: 330), .init(x: 945, y: 310)]),
            .init(id: "U2", from: "G8", to: "G5", label: "USB", kind: "usb", points: [.init(x: 1200, y: 539), .init(x: 1235, y: 539), .init(x: 1235, y: 270), .init(x: 1200, y: 270)], labelPosition: .init(x: 1150, y: 462)),
            .init(id: "N1", from: "G3", to: "G5", label: "Ethernet ↔ Merlin USB-LAN", kind: "usb", points: [.init(x: 580, y: 185), .init(x: 580, y: 115), .init(x: 1150, y: 115), .init(x: 1150, y: 185)], labelPosition: .init(x: 850, y: 128)),
            .init(id: "W1", from: "G10", to: "G5", label: "WLAN vor Ort", kind: "wifi", points: [.init(x: 850, y: 474), .init(x: 885, y: 474), .init(x: 885, y: 270), .init(x: 920, y: 270)], labelPosition: .init(x: 790, y: 390)),
            .init(id: "S1", from: "S1", to: "S2", label: "virtuell", kind: "virtual"),
            .init(id: "S2", from: "S2", to: "S3", label: "Routing", kind: "virtual"),
            .init(id: "B1", from: "S3", to: "G11", label: "Bluetooth", kind: "virtual")
        ])
    func validate() throws {
        let ids = Set(nodes.map(\.id)); let kinds: Set<String> = ["video", "usb", "audio", "virtual", "wifi"]
        guard !title.isEmpty, title.count <= 90, notes.count <= 650,
              !nodes.isEmpty, nodes.count <= 40, links.count <= 60,
              ids.count == nodes.count, Set(links.map(\.id)).count == links.count else { throw PlanError.invalid }
        for node in nodes {
            guard !node.id.isEmpty, node.id.count <= 12, node.title.count <= 60, node.detail.count <= 140, node.material.count <= 160,
                  kinds.contains(node.kind), [node.x, node.y, node.width, node.height].allSatisfy(\.isFinite),
                  node.x >= 20, node.y >= 105, node.width >= 100, node.height >= 65,
                  node.x + node.width <= 1240, node.y + node.height <= 750 else { throw PlanError.invalid }
        }
        for link in links {
            guard !link.id.isEmpty, link.id.count <= 12, link.label.count <= 80, kinds.contains(link.kind),
                  ids.contains(link.from), ids.contains(link.to), link.from != link.to, link.points.count <= 20,
                  link.labelPosition.map({ $0.x.isFinite && $0.y.isFinite && (15...1245).contains($0.x) && (100...755).contains($0.y) }) ?? true,
                  link.points.allSatisfy({ $0.x.isFinite && $0.y.isFinite && (15...1245).contains($0.x) && (100...755).contains($0.y) }) else { throw PlanError.invalid }
        }
    }
    var json: String {
        let encoder = JSONEncoder(); encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        return (try? String(data: encoder.encode(self), encoding: .utf8)) ?? ""
    }
    static func parse(_ text: String) throws -> WiringPlan {
        guard text.utf8.count <= 512_000 else { throw PlanError.invalid }
        let plan = try JSONDecoder().decode(WiringPlan.self, from: Data(text.utf8)); try plan.validate(); return plan
    }
}
enum PlanError: LocalizedError {
    case invalid
    var errorDescription: String? { "Plan ungültig: eindeutige IDs, vorhandene Verbindungsziele und begrenzte Texte/Positionen innerhalb der Zeichenfläche erforderlich (x 20–1240, y 105–750)." }
}

enum PlanDrawing {
    static let size = NSSize(width: 1260, height: 890)
    static let ink = NSColor(calibratedRed: 0.09, green: 0.17, blue: 0.26, alpha: 1)
    static func color(_ kind: String) -> NSColor {
        switch kind {
        case "video": return NSColor(calibratedRed: 0.05, green: 0.5, blue: 0.3, alpha: 1)
        case "usb": return NSColor(calibratedRed: 0.12, green: 0.36, blue: 0.7, alpha: 1)
        case "audio": return NSColor(calibratedRed: 0.8, green: 0.23, blue: 0.23, alpha: 1)
        case "wifi": return NSColor(calibratedRed: 0.8, green: 0.43, blue: 0.03, alpha: 1)
        default: return NSColor(calibratedRed: 0.5, green: 0.3, blue: 0.7, alpha: 1)
        }
    }
    static func text(_ text: String, _ rect: NSRect, size: CGFloat = 12, bold: Bool = false,
                     color: NSColor = ink, centered: Bool = false) {
        let style = NSMutableParagraphStyle(); style.alignment = centered ? .center : .left
        style.lineBreakMode = .byWordWrapping
        (text as NSString).draw(in: rect, withAttributes: [.font: bold ? NSFont.boldSystemFont(ofSize: size) : NSFont.systemFont(ofSize: size),
                                                         .foregroundColor: color, .paragraphStyle: style])
    }
    static func header(_ title: String, subtitle: String) {
        NSColor.white.setFill(); NSRect(origin: .zero, size: size).fill()
        ink.setFill(); NSRect(x: 0, y: 0, width: 1260, height: 85).fill()
        text(title, NSRect(x: 30, y: 20, width: 1200, height: 32), size: 25, bold: true, color: .white)
        text(subtitle, NSRect(x: 30, y: 57, width: 1200, height: 22), size: 12, color: .white)
    }
    static func draw(_ plan: WiringPlan, control: MicrophoneControl) {
        header(plan.title, subtitle: "Geräte- und Verkabelungsplan · \(control.rawValue) · HDMI-Belegung vor Ort bestätigen")
        for (index, item) in [("video", "HDMI / Video"), ("usb", "USB / LAN"), ("audio", "Audio"), ("virtual", "Audio virtuell / Bluetooth"), ("wifi", "WLAN / iPad")].enumerated() {
            let x = CGFloat(30 + index * 245); color(item.0).setFill(); NSRect(x: x, y: 94, width: 18, height: 4).fill()
            text(item.1, NSRect(x: x + 24, y: 89, width: 220, height: 20), size: 11)
        }
        text("Teams-Ton zum JBL · Software und Bluetooth auf Merlin", NSRect(x: 30, y: 620, width: 1170, height: 24), size: 17, bold: true, color: color("virtual"))
        for link in plan.links {
            guard let from = plan.nodes.first(where: { $0.id == link.from }), let to = plan.nodes.first(where: { $0.id == link.to }) else { continue }
            let points = link.points.isEmpty ? [NSPoint(x: from.rect.maxX, y: from.rect.midY), NSPoint(x: to.rect.minX, y: to.rect.midY)] : link.points.map(\.point)
            guard points.count > 1 else { continue }
            let path = NSBezierPath(); path.move(to: points[0]); for point in points.dropFirst() { path.line(to: point) }
            path.lineWidth = 2.5
            if link.kind == "wifi" || link.id == "B1" { path.setLineDash([6, 4], count: 2, phase: 0) }
            color(link.kind).setStroke(); path.stroke()
            let end = points[points.count-1], prev = points[points.count-2]
            let angle = atan2(end.y-prev.y, end.x-prev.x)
            let arrow = NSBezierPath(); arrow.move(to: end)
            arrow.line(to: NSPoint(x: end.x - 10*cos(angle-0.4), y: end.y - 10*sin(angle-0.4)))
            arrow.line(to: NSPoint(x: end.x - 10*cos(angle+0.4), y: end.y - 10*sin(angle+0.4)))
            arrow.close(); color(link.kind).setFill(); arrow.fill()
            // Label on the longest segment, outside device boxes for the supplied layout.
            let segment = zip(points, points.dropFirst()).max { hypot($0.1.x-$0.0.x, $0.1.y-$0.0.y) < hypot($1.1.x-$1.0.x, $1.1.y-$1.0.y) }!
            let vertical = abs(segment.1.y-segment.0.y) > abs(segment.1.x-segment.0.x)
            let label = "\(link.id) · \(link.label)"
            let width = min(450, (label as NSString).size(withAttributes: [.font: NSFont.boldSystemFont(ofSize: 10)]).width + 8)
            let center = link.labelPosition?.point ?? NSPoint(x: (segment.0.x+segment.1.x)/2, y: (segment.0.y+segment.1.y)/2 - (vertical ? 12 : 20))
            let labelRect = NSRect(x: max(15, min(1245-width, center.x-width/2)), y: center.y, width: width, height: 18)
            NSColor.white.setFill(); labelRect.fill()
            text(label, labelRect, size: 10, bold: true, color: color(link.kind), centered: true)
        }
        for node in plan.nodes {
            let box = NSBezierPath(roundedRect: node.rect, xRadius: 12, yRadius: 12)
            NSColor(calibratedWhite: 0.96, alpha: 1).setFill(); box.fill(); color(node.kind).setStroke(); box.lineWidth = 1.6; box.stroke()
            text(node.id, NSRect(x: node.x+10, y: node.y+7, width: node.width-20, height: 16), size: 11, bold: true, color: color(node.kind))
            text(node.title, NSRect(x: node.x+8, y: node.y+28, width: node.width-16, height: 24), size: 14, bold: true, centered: true)
            text(node.detail, NSRect(x: node.x+8, y: node.y+53, width: node.width-16, height: node.height-55), size: 12, centered: true)
        }
        text(plan.notes, NSRect(x: 30, y: 775, width: 1200, height: 65), size: 13, bold: true)
        text("Planstand: \(Date().formatted(date: .numeric, time: .shortened)) · Bearbeitbar als JSON · Seite 1", NSRect(x: 30, y: 855, width: 1200, height: 20), size: 10)
    }
    // Material pages paginate instead of clipping future additions.
    static func materialRows(_ plan: WiringPlan, control: MicrophoneControl) -> [(String, String)] {
        plan.nodes.map { ($0.id, "\($0.title) · \($0.material)") }
        + plan.links.map { ($0.id, "\($0.from) → \($0.to): \($0.label)") }
        + [("Software", "Teams: Kamera OBS Virtual Camera; Lautsprecher BlackHole; Mikrofon USB-Funkmikrofone. OBS: ATEM-Quelle, Programmprojektor auf HDMI-Beamer."),
           ("Steuerung", "\(control.rawValue): Connection und Feedback testen. Nur eine Mikrofonsteuerung verwenden. LadioCast-Saalton separat manuell prüfen/steuern.")]
    }
    static func material(_ rows: ArraySlice<(String, String)>, page: Int) {
        header("Geräte, Kabelliste und Software", subtitle: "Zuordnung der Kennzeichen · Aufbaucheck vor jeder Veranstaltung")
        for (index, row) in rows.enumerated() {
            let x: CGFloat = index < 14 ? 30 : 650
            let y = CGFloat(110 + (index % 14) * 51)
            (index % 2 == 0 ? NSColor(calibratedWhite: 0.95, alpha: 1) : .white).setFill()
            NSRect(x: x, y: y, width: 580, height: 50).fill()
            text(row.0, NSRect(x: x+8, y: y+7, width: 76, height: 42), size: 10, bold: true)
            text(row.1, NSRect(x: x+88, y: y+5, width: 484, height: 44), size: 10)
        }
        text("Seite \(page) · Geräte und Portbelegung vor Ort prüfen. Export ändert keine Gerätekonfiguration.", NSRect(x: 30, y: 855, width: 1200, height: 20), size: 10)
    }
    static func pages(_ plan: WiringPlan, control: MicrophoneControl) -> [NSView] {
        var pages: [NSView] = [PlanPageView(plan: plan, control: control)]
        let rows = materialRows(plan, control: control)
        for offset in stride(from: 0, to: rows.count, by: 28) {
            pages.append(MaterialPageView(rows: Array(rows[offset..<min(offset+28, rows.count)]), page: pages.count+1))
        }
        return pages
    }
    static func pdf(_ plan: WiringPlan, control: MicrophoneControl) throws -> Data {
        try plan.validate()
        let document = PDFDocument()
        for view in pages(plan, control: control) {
            let single = PDFDocument(data: view.dataWithPDF(inside: view.bounds))
            guard let page = single?.page(at: 0) else { throw PlanError.invalid }
            document.insert(page, at: document.pageCount)
        }
        guard let data = document.dataRepresentation() else { throw PlanError.invalid }; return data
    }
}
final class PlanPageView: NSView {
    var plan: WiringPlan
    var control: MicrophoneControl
    override var isFlipped: Bool { true }
    init(plan: WiringPlan, control: MicrophoneControl) {
        self.plan = plan; self.control = control
        super.init(frame: NSRect(origin: .zero, size: PlanDrawing.size))
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
    override func draw(_ dirtyRect: NSRect) { PlanDrawing.draw(plan, control: control) }
}
final class MaterialPageView: NSView {
    let rows: [(String, String)]; let page: Int
    override var isFlipped: Bool { true }
    init(rows: [(String, String)], page: Int) {
        self.rows = rows; self.page = page
        super.init(frame: NSRect(origin: .zero, size: PlanDrawing.size))
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
    override func draw(_ dirtyRect: NSRect) { PlanDrawing.material(rows[...], page: page) }
}
