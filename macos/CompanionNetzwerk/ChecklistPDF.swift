import Foundation
import AppKit
import PDFKit

enum ChecklistPDFError: LocalizedError {
    case busy, changed, rendering
    var errorDescription: String? {
        switch self {
        case .busy: return "Eine Prüfung oder ein PDF-Export läuft bereits. Bitte kurz warten."
        case .changed: return "Profil, Port oder Durchlauf wurde während der Prüfung geändert. Bitte den PDF-Export erneut starten."
        case .rendering: return "Die PDF-Checkliste konnte nicht erstellt werden."
        }
    }
}

// Native PDFKit forms: no Python or external service required in the installed app.
enum ChecklistPDF {
    static let size = NSSize(width: 595.28, height: 841.89)
    static func date(_ date: Date) -> String {
        let formatter = DateFormatter(); formatter.locale = Locale(identifier: "de_DE")
        formatter.dateFormat = "dd.MM.yyyy, HH:mm:ss zzz"
        return formatter.string(from: date)
    }
    static func make(state: MerlinState, checks: [Diagnostic], checkedAt: Date,
                     storageError: String = "") throws -> Data {
        let builder = ChecklistPDFBuilder(checkedAt: checkedAt)
        let total = ChecklistItem.all.count
        let confirmed = ChecklistItem.all.filter { state.run.confirmations[$0.id] != nil }.count
        let outstanding = state.run.outstanding(checks)
        builder.newPage("Geräte, Strom und Netzwerk")
        builder.field("event", label: "Veranstaltung", x: 40, y: 100, width: 310, value: state.run.eventName)
        builder.field("event_date", label: "Datum der MV", x: 370, y: 100, width: 185)
        builder.field("checked_by", label: "Geprüft von", x: 40, y: 148, width: 310)
        builder.y = 148
        builder.text("Mikrofonsteuerung: " + state.profile.microphoneControl.rawValue, x: 370, width: 185, size: 9, bold: true)
        builder.y = 195
        builder.paragraph("\(confirmed) von \(total) manuell bestätigt. " +
            (outstanding == 0 && storageError.isEmpty ? "Bereit für MV (Stand der Prüfung)." : "Noch \(outstanding) Punkte offen / ungeklärt; keine Endfreigabe."), bold: true)
        builder.paragraph("Durchlauf seit \(date(state.run.createdAt)). Häkchen und Bestätigungszeiten aus der App übernommen. Alle Punkte sind Pflicht, soweit nicht als optional markiert. Technik ist eine Momentaufnahme; Funktionstests bleiben erforderlich.", size: 9)
        if !storageError.isEmpty { builder.paragraph(storageError, size: 9, color: .systemRed) }
        var number = 0
        for (groupIndex, categories) in [["A", "B"], ["C", "D"], ["E", "F"]].enumerated() {
            if groupIndex > 0 {
                builder.newPage(groupIndex == 1 ? "Video und Audio" : "Companion, iPad und Endkontrolle")
                builder.paragraph("Manuelle Funktionschecks. Laufende Apps oder erreichbare Ports ersetzen keine Bild-, Ton- oder Verbindungstests.", size: 9)
            }
            for category in categories {
                let items = ChecklistItem.all.filter { $0.category.hasPrefix(category) }
                builder.section(items[0].category)
                for item in items {
                    number += 1
                    let title = String(format: "%02d  ", number) + item.title + (state.run.required(item) ? "" : " (optional)")
                    let date = state.run.confirmations[item.id]
                    let titleHeight = builder.height(title, width: 489, size: 10.4, bold: true)
                    let helpHeight = builder.height(item.help, width: 489, size: 9)
                    builder.ensure(titleHeight + helpHeight + (date == nil ? 17 : 32))
                    let top = builder.y
                    builder.widget(.init(name: "check_" + item.id,
                        rect: NSRect(x: 42, y: top, width: 13, height: 13), checked: date != nil, value: ""))
                    builder.text(title, x: 66, width: 489, size: 10.4, bold: true)
                    builder.text(item.help, x: 66, width: 489, size: 9, color: PlanDrawing.ink.withAlphaComponent(0.82))
                    if let date = date { builder.text("Manuell bestätigt: " + self.date(date), x: 66, width: 489, size: 8.3) }
                    if let note = state.run.customInstructions[item.id], !note.isEmpty {
                        builder.paragraph("Vor Ort: " + note, x: 66, width: 489, size: 9)
                    }
                    builder.rule()
                }
            }
        }
        builder.newPage("Technischer Status und offener manueller Prüfbedarf")
        builder.paragraph("Frisch auf Merlin geprüft: \(date(checkedAt)). Gewählte Mikrofonsteuerung: \(state.profile.microphoneControl.rawValue).", bold: true)
        builder.paragraph("GEPRÜFT bestätigt nur die beschriebene Beobachtung. FEHLER bedeutet zum Prüfzeitpunkt nicht bestätigt. MANUELL bedeutet nicht zuverlässig technisch abfragbar. Nach Änderungen in der App erneut prüfen.", size: 9)
        if checks.isEmpty {
            builder.paragraph("Nicht geprüft: keine technischen Ergebnisse vorhanden.", bold: true, color: .systemOrange)
        }
        for check in checks {
            let optional = (state.profile.microphoneControl == .listener && ["mutedeck", "mutedeckPort"].contains(check.id))
                || (state.profile.microphoneControl == .muteDeck && check.id == "listener")
            let title = check.title + (optional ? " (optional)" : "")
            let color: NSColor = check.status == .checked ? .systemGreen : check.status == .failed ? .systemRed : .systemOrange
            let status = check.status == .checked ? "GEPRÜFT" : check.status == .failed ? "FEHLER" : check.status == .manual ? "MANUELL PRÜFEN" : "NICHT GEPRÜFT"
            let detail = check.id == "usbMic" && state.profile.usbMicrophoneName.isEmpty
                ? "Kein USB-Empfängername im Profil hinterlegt. Tatsächlichen USB-Funkmikrofoneingang und die Teams-Auswahl manuell kontrollieren." : check.detail
            builder.ensure(builder.height(title, width: 365, size: 10.4, bold: true) + builder.height(detail, width: 515, size: 9) + 20)
            let top = builder.y
            builder.text(title, x: 40, width: 365, size: 10.4, bold: true)
            builder.addText(status, rect: NSRect(x: 412, y: top, width: 143, height: 18), size: 8.5, bold: true, color: color)
            builder.text(detail, x: 40, width: 515, size: 9)
            builder.rule()
        }
        builder.paragraph("Offene Pflichtfehler vor der MV klären. Ping bestätigt weder Gerätetyp noch Companion-Connection. PDF-Häkchen ändern weder App noch Statusmomentaufnahme.", size: 9)
        let document = PDFDocument()
        for (index, layout) in builder.pages.enumerated() {
            layout.number = index + 1; layout.total = builder.pages.count
            let view = ChecklistPDFPageView(layout: layout)
            guard let page = PDFDocument(data: view.dataWithPDF(inside: view.bounds))?.page(at: 0) else { throw ChecklistPDFError.rendering }
            document.insert(page, at: document.pageCount)
            for widget in layout.widgets {
                // Layout is top-down; PDF annotation coordinates are bottom-up.
                let bounds = NSRect(x: widget.rect.minX, y: size.height - widget.rect.maxY,
                                    width: widget.rect.width, height: widget.rect.height)
                let annotation = PDFAnnotation(bounds: bounds, forType: .widget, withProperties: nil)
                annotation.shouldPrint = true
                annotation.backgroundColor = .white
                annotation.color = .white
                let border = PDFBorder(); border.lineWidth = 0.7; annotation.border = border
                if let checked = widget.checked {
                    annotation.widgetFieldType = .button
                    annotation.widgetControlType = .checkBoxControl
                    annotation.buttonWidgetState = checked ? .onState : .offState
                } else {
                    annotation.widgetFieldType = .text
                    annotation.font = NSFont.systemFont(ofSize: 9)
                    annotation.fontColor = PlanDrawing.ink
                    annotation.widgetStringValue = widget.value
                    annotation.isMultiline = widget.name.hasPrefix("notes_")
                }
                annotation.fieldName = widget.name
                page.addAnnotation(annotation)
            }
        }
        document.documentAttributes = [PDFDocumentAttribute.titleAttribute: "MV Merlin - Checkliste mit aktuellem Status",
                                       PDFDocumentAttribute.authorAttribute: "MV Medienregie", PDFDocumentAttribute.creationDateAttribute: Date()]
        guard let data = document.dataRepresentation() else { throw ChecklistPDFError.rendering }
        return try PDFFormRegistry.register(in: data)
    }
}

private struct ChecklistPDFText {
    let value: String; let rect: NSRect; let size: CGFloat; let bold: Bool; let color: NSColor
}
private struct ChecklistPDFWidget {
    let name: String; let rect: NSRect; let checked: Bool?; let value: String
}
private final class ChecklistPDFLayout {
    let title: String; let checkedAt: Date
    var number = 0; var total = 0
    var texts: [ChecklistPDFText] = []
    var rules: [CGFloat] = []
    var widgets: [ChecklistPDFWidget] = []
    init(title: String, checkedAt: Date) { self.title = title; self.checkedAt = checkedAt }
}
private final class ChecklistPDFBuilder {
    let checkedAt: Date
    var pages: [ChecklistPDFLayout] = []
    var y: CGFloat = 100
    var current: ChecklistPDFLayout { pages.last! }
    init(checkedAt: Date) { self.checkedAt = checkedAt }
    func newPage(_ title: String) {
        let layout = ChecklistPDFLayout(title: title, checkedAt: checkedAt)
        layout.texts.append(.init(value: "Bemerkungen / Maßnahmen / Nachprüfung mit Uhrzeit", rect: NSRect(x: 40, y: 738, width: 515, height: 16), size: 9, bold: true, color: PlanDrawing.ink))
        layout.widgets.append(.init(name: "notes_\(pages.count+1)", rect: NSRect(x: 40, y: 759, width: 515, height: 40), checked: nil, value: ""))
        pages.append(layout); y = 100
    }
    func height(_ value: String, width: CGFloat, size: CGFloat, bold: Bool = false) -> CGFloat {
        let font = bold ? NSFont.boldSystemFont(ofSize: size) : NSFont.systemFont(ofSize: size)
        return ceil((value as NSString).boundingRect(with: NSSize(width: width, height: .greatestFiniteMagnitude),
            options: [.usesLineFragmentOrigin, .usesFontLeading], attributes: [.font: font]).height) + 1
    }
    func ensure(_ amount: CGFloat) {
        if y + amount > 718 { newPage(current.title + " (Fortsetzung)") }
    }
    func addText(_ value: String, rect: NSRect, size: CGFloat, bold: Bool = false, color: NSColor = PlanDrawing.ink) {
        current.texts.append(.init(value: value, rect: rect, size: size, bold: bold, color: color))
    }
    func text(_ value: String, x: CGFloat = 40, width: CGFloat = 515, size: CGFloat = 9.5,
              bold: Bool = false, color: NSColor = PlanDrawing.ink) {
        let h = height(value, width: width, size: size, bold: bold)
        addText(value, rect: NSRect(x: x, y: y, width: width, height: h), size: size, bold: bold, color: color)
        y += h + 1
    }
    func paragraph(_ value: String, x: CGFloat = 40, width: CGFloat = 515, size: CGFloat = 9.5,
                   bold: Bool = false, color: NSColor = PlanDrawing.ink) {
        // Split freely edited notes/labels into bounded blocks so additions paginate.
        var chunk = ""
        for word in value.split(whereSeparator: { $0.isWhitespace }) {
            if chunk.count + word.count > 400 && !chunk.isEmpty {
                ensure(height(chunk, width: width, size: size, bold: bold) + 6)
                text(chunk, x: x, width: width, size: size, bold: bold, color: color); chunk = ""
            }
            // Even a single long token must not make an unbounded page block.
            var token = String(word)
            while token.count > 400 {
                if !chunk.isEmpty { ensure(height(chunk, width: width, size: size, bold: bold)); text(chunk, x: x, width: width, size: size, bold: bold, color: color); chunk = "" }
                let part = String(token.prefix(400)); token = String(token.dropFirst(400))
                ensure(height(part, width: width, size: size, bold: bold)); text(part, x: x, width: width, size: size, bold: bold, color: color)
            }
            chunk += (chunk.isEmpty ? "" : " ") + token
        }
        if !chunk.isEmpty { ensure(height(chunk, width: width, size: size, bold: bold) + 6); text(chunk, x: x, width: width, size: size, bold: bold, color: color) }
        y += 6
    }
    func section(_ title: String) { ensure(95); y += 6; text(title, size: 12, bold: true); y += 7 }
    func rule() { y += 3; current.rules.append(y); y += 9 }
    func widget(_ widget: ChecklistPDFWidget) { current.widgets.append(widget) }
    func field(_ name: String, label: String, x: CGFloat, y: CGFloat, width: CGFloat, value: String = "") {
        addText(label, rect: NSRect(x: x, y: y, width: width, height: 14), size: 8, color: .darkGray)
        widget(.init(name: name, rect: NSRect(x: x, y: y+17, width: width, height: 21), checked: nil, value: value))
    }
}
private final class ChecklistPDFPageView: NSView {
    let layout: ChecklistPDFLayout
    override var isFlipped: Bool { true }
    init(layout: ChecklistPDFLayout) { self.layout = layout; super.init(frame: NSRect(origin: .zero, size: ChecklistPDF.size)) }
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
    override func draw(_ dirtyRect: NSRect) {
        NSColor.white.setFill(); bounds.fill()
        PlanDrawing.ink.setFill(); NSRect(x: 0, y: 0, width: bounds.width, height: 76).fill()
        PlanDrawing.text("MV-Checkliste | Merlin", NSRect(x: 40, y: 17, width: 515, height: 29), size: 21, bold: true, color: .white)
        PlanDrawing.text(layout.title, NSRect(x: 40, y: 50, width: 515, height: 19), size: 10, color: .white)
        for text in layout.texts { PlanDrawing.text(text.value, text.rect, size: text.size, bold: text.bold, color: text.color) }
        NSColor(calibratedWhite: 0.8, alpha: 1).setStroke()
        for widget in layout.widgets where widget.checked == nil {
            let outline = NSBezierPath(rect: widget.rect); outline.lineWidth = 0.6; outline.stroke()
        }
        for y in layout.rules { let path = NSBezierPath(); path.move(to: NSPoint(x: 40, y: y)); path.line(to: NSPoint(x: 555, y: y)); path.lineWidth = 0.4; path.stroke() }
        PlanDrawing.text("Seite \(layout.number) von \(layout.total) · Technikstand: \(ChecklistPDF.date(layout.checkedAt))", NSRect(x: 40, y: 810, width: 515, height: 12), size: 7)
        PlanDrawing.text("Anklickbar oder ausdrucken. PDF-Häkchen ändern weder App noch Statusmomentaufnahme.", NSRect(x: 40, y: 823, width: 515, height: 12), size: 7)
    }
}
