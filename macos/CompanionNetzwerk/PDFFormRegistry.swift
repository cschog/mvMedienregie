import Foundation

// PDFKit serializes newly created widgets inline in /Annots but can omit the
// catalog's /AcroForm. Register the SAME widgets as indirect fields so readers
// other than PDFKit can save their values. This only handles our own classic-xref
// PDFKit output; it is not an importer/repair tool for arbitrary PDF files.
enum PDFFormRegistry {
    private struct Ref: Hashable { let id: Int; let generation: Int; var text: String { "\(id) \(generation) R" } }
    private struct Value {
        let bytes: [UInt8]
        func space(_ b: UInt8) -> Bool { [0, 9, 10, 12, 13, 32].contains(b) }
        func delimiter(_ b: UInt8) -> Bool { space(b) || [40, 41, 60, 62, 91, 93, 47, 37].contains(b) }
        func skip(_ start: Int) -> Int {
            var p = start
            while p < bytes.count {
                if space(bytes[p]) { p += 1 }
                else if bytes[p] == 37 { while p < bytes.count && bytes[p] != 10 && bytes[p] != 13 { p += 1 } }
                else { break }
            }
            return p
        }
        func end(_ start: Int, depth: Int = 0) throws -> Int {
            let p = skip(start)
            guard p < bytes.count, depth < 50 else { throw ChecklistPDFError.rendering }
            if bytes[p] == 40 {
                var i = p + 1; var nesting = 1
                while i < bytes.count {
                    if bytes[i] == 92 { i += 2; continue }
                    if bytes[i] == 40 { nesting += 1 }
                    if bytes[i] == 41 { nesting -= 1; if nesting == 0 { return i+1 } }
                    i += 1
                }
            } else if bytes[p] == 60 {
                if p+1 < bytes.count && bytes[p+1] == 60 {
                    var i = p+2
                    while i < bytes.count {
                        i = skip(i)
                        if i+1 < bytes.count && bytes[i] == 62 && bytes[i+1] == 62 { return i+2 }
                        i = try end(i, depth: depth+1)
                    }
                } else if let i = bytes[(p+1)...].firstIndex(of: 62) { return i+1 }
            } else if bytes[p] == 91 {
                var i = p+1
                while i < bytes.count {
                    i = skip(i); if i < bytes.count && bytes[i] == 93 { return i+1 }
                    i = try end(i, depth: depth+1)
                }
            } else {
                var i = p + 1
                while i < bytes.count && !delimiter(bytes[i]) { i += 1 }
                // An indirect reference is one value, not three separate tokens.
                if Int(string(p..<i)) != nil {
                    let second = skip(i); var e = second
                    while e < bytes.count && !delimiter(bytes[e]) { e += 1 }
                    let r = skip(e)
                    if Int(string(second..<e)) != nil && r < bytes.count && bytes[r] == 82 && (r+1 == bytes.count || delimiter(bytes[r+1])) { return r+1 }
                }
                return i
            }
            throw ChecklistPDFError.rendering
        }
        func string(_ range: Range<Int>) -> String { String(bytes: bytes[range], encoding: .isoLatin1) ?? "" }
        var all: String { string(0..<bytes.count) }
        func entries() throws -> [String: Range<Int>] {
            var result: [String: Range<Int>] = [:]; var p = skip(0)
            guard p+1 < bytes.count && bytes[p] == 60 && bytes[p+1] == 60 else { throw ChecklistPDFError.rendering }
            p += 2
            while p < bytes.count {
                p = skip(p)
                if p+1 < bytes.count && bytes[p] == 62 && bytes[p+1] == 62 { return result }
                guard bytes[p] == 47 else { throw ChecklistPDFError.rendering }
                let keyEnd = try end(p); let key = string((p+1)..<keyEnd)
                let start = skip(keyEnd); let valueEnd = try end(start)
                guard result[key] == nil else { throw ChecklistPDFError.rendering }
                result[key] = start..<valueEnd; p = valueEnd
            }
            throw ChecklistPDFError.rendering
        }
        func replacing(_ key: String, with text: String) throws -> Value {
            var copy = bytes
            let ranges = try entries()
            if let range = ranges[key] { copy.replaceSubrange(range, with: text.utf8) }
            else { let close = try end(0)-2; copy.insert(contentsOf: Array(" /\(key) \(text) ".utf8), at: close) }
            return Value(bytes: copy)
        }
        func ref() -> Ref? {
            let parts = all.split(whereSeparator: { $0.isWhitespace })
            guard parts.count == 3, parts[2] == "R", let id = Int(parts[0]), let gen = Int(parts[1]) else { return nil }
            return Ref(id: id, generation: gen)
        }
        func value(_ range: Range<Int>) -> Value { Value(bytes: Array(bytes[range])) }
    }
    static func register(in data: Data) throws -> Data {
        let bytes = [UInt8](data)
        let tail = String(decoding: bytes.suffix(3000), as: UTF8.self)
        let regex = try NSRegularExpression(pattern: #"startxref\s+(\d+)\s+%%EOF\s*$"#)
        guard let match = regex.firstMatch(in: tail, range: NSRange(tail.startIndex..., in: tail)),
              let range = Range(match.range(at: 1), in: tail), let oldXref = Int(tail[range]), oldXref < bytes.count else { throw ChecklistPDFError.rendering }
        let xref = Value(bytes: Array(bytes[oldXref...]))
        let lines = xref.all.components(separatedBy: .newlines)
        guard lines.first == "xref" else { throw ChecklistPDFError.rendering }
        var offsets: [Ref: Int] = [:]; var i = 1
        while i < lines.count && lines[i] != "trailer" {
            if lines[i].isEmpty { i += 1; continue }
            let header = lines[i].split(separator: " ")
            guard header.count == 2, let first = Int(header[0]), let count = Int(header[1]), count > 0, count < 100_000 else { throw ChecklistPDFError.rendering }
            i += 1
            for number in first..<(first+count) {
                guard i < lines.count else { throw ChecklistPDFError.rendering }
                let entry = lines[i].split(separator: " "); i += 1
                guard entry.count == 3, let offset = Int(entry[0]), let generation = Int(entry[1]) else { throw ChecklistPDFError.rendering }
                if entry[2] == "n" && offset > 0 { offsets[Ref(id: number, generation: generation)] = offset }
            }
        }
        guard i < lines.count else { throw ChecklistPDFError.rendering }
        let trailerText = lines.dropFirst(i+1).joined(separator: "\n")
        let trailerParser = Value(bytes: Array(trailerText.utf8))
        let trailer = trailerParser.value(trailerParser.skip(0)..<(try trailerParser.end(0)))
        let trailerEntries = try trailer.entries()
        guard trailerEntries["Encrypt"] == nil, let rootRange = trailerEntries["Root"],
              let rootRef = trailer.value(rootRange).ref(), let sizeRange = trailerEntries["Size"],
              let firstNewID = Int(trailer.value(sizeRange).all) else { throw ChecklistPDFError.rendering }
        let ordered = offsets.values.sorted() + [oldXref]
        func object(_ ref: Ref) throws -> Value {
            guard let start = offsets[ref], let finish = ordered.first(where: { $0 > start }), finish <= bytes.count else { throw ChecklistPDFError.rendering }
            let raw = Value(bytes: Array(bytes[start..<finish]))
            let objectHeader = "\(ref.id) \(ref.generation) obj"
            guard raw.all.hasPrefix(objectHeader) else { throw ChecklistPDFError.rendering }
            let p = raw.skip(objectHeader.utf8.count)
            return raw.value(p..<(try raw.end(p)))
        }
        let root = try object(rootRef)
        if try root.entries()["AcroForm"] != nil { return data }
        var next = firstNewID
        var updates: [(Ref, Value)] = []
        func create(_ value: Value) -> Ref {
            let ref = Ref(id: next, generation: 0); next += 1; updates.append((ref, value)); return ref
        }
        func ascii(_ text: String) -> Value { Value(bytes: Array(text.utf8)) }
        let font = create(ascii("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"))
        var fields: [Ref] = []; var names = Set<String>()
        for ref in offsets.keys.sorted(by: { $0.id < $1.id }) {
            // Only page dictionaries can own our widget arrays.
            let value = try object(ref)
            guard value.bytes.starts(with: [60, 60]) else { continue }
            let entries = try value.entries()
            guard let type = entries["Type"], value.value(type).all == "/Page", let annotsRange = entries["Annots"] else { continue }
            let annotsValue = value.value(annotsRange)
            let annots = try annotsValue.ref().map(object) ?? annotsValue
            guard annots.bytes.first == 91 else { throw ChecklistPDFError.rendering }
            var p = 1; var refs: [String] = []
            while true {
                p = annots.skip(p)
                guard p < annots.bytes.count else { throw ChecklistPDFError.rendering }
                if annots.bytes[p] == 93 { break }
                let end = try annots.end(p); let entry = annots.value(p..<end); p = end
                var widget = try entry.ref().map(object) ?? entry
                let keys = try widget.entries()
                guard let subtype = keys["Subtype"], widget.value(subtype).all == "/Widget" else { refs.append(entry.all); continue }
                guard let name = keys["T"], keys["FT"] != nil, names.insert(widget.value(name).all).inserted else { throw ChecklistPDFError.rendering }
                if let fieldType = keys["FT"], widget.value(fieldType).all == "/Tx" {
                    widget = try widget.replacing("DA", with: "(/Helv 9 Tf 0 g)")
                }
                let field = create(widget); fields.append(field); refs.append(field.text)
            }
            let array = create(ascii("[ " + refs.joined(separator: " ") + " ]"))
            updates.append((ref, try value.replacing("Annots", with: array.text)))
        }
        guard fields.count >= 24 else { throw ChecklistPDFError.rendering }
        let form = create(ascii("<< /Fields [ \(fields.map(\.text).joined(separator: " ")) ] /NeedAppearances false /DA (/Helv 9 Tf 0 g) /DR << /Font << /Helv \(font.text) >> >> >>"))
        updates.append((rootRef, try root.replacing("AcroForm", with: form.text)))
        var result = data; result.append(Data("\n".utf8)); var positions: [Ref: Int] = [:]
        for (ref, value) in updates {
            positions[ref] = result.count
            result.append(Data("\(ref.id) \(ref.generation) obj\n".utf8)); result.append(contentsOf: value.bytes)
            result.append(Data("\nendobj\n".utf8))
        }
        let newXref = result.count
        result.append(Data("xref\n".utf8))
        for ref in positions.keys.sorted(by: { $0.id < $1.id }) {
            result.append(Data("\(ref.id) 1\n".utf8))
            result.append(Data(String(format: "%010d %05d n \n", positions[ref]!, ref.generation).utf8))
        }
        let updatedTrailer = try trailer.replacing("Size", with: String(next)).replacing("Prev", with: String(oldXref))
        result.append(Data("trailer\n".utf8)); result.append(contentsOf: updatedTrailer.bytes)
        result.append(Data("\nstartxref\n\(newXref)\n%%EOF\n".utf8))
        return result
    }
}
