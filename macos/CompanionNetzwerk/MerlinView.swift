import SwiftUI
import Combine
import AppKit
import UniformTypeIdentifiers

typealias MerlinSnapshotReader = (MerlinProfile, Int?, [String: AppObservation], @escaping (MerlinSnapshot) -> Void) -> Void

final class MerlinModel: ObservableObject {
    @Published var state: MerlinState
    @Published var checks: [Diagnostic] = []
    @Published var checkedAt: Date?
    @Published var loading = false
    @Published var exportingPDF = false
    @Published var message = ""
    @Published var storageError = ""
    @Published var audioInventory: [AudioDeviceInfo] = []
    private var loadFailed = false
    private let storage: MerlinStorage
    private let snapshotReader: MerlinSnapshotReader
    private var checkRevision = UUID()
    private var companionPort: Int {
        let saved = UserDefaults.standard.integer(forKey: "companionPort")
        return saved == 0 ? 8000 : saved
    }
    init(storage: MerlinStorage = .local, snapshotReader: @escaping MerlinSnapshotReader = { profile, port, apps, done in
        DispatchQueue.global(qos: .userInitiated).async {
            done(NativeInventory.snapshot(profile: profile, companionPort: port, apps: apps))
        }
    }) {
        self.storage = storage
        self.snapshotReader = snapshotReader
        do { state = try storage.load() }
        catch { state = MerlinState(); loadFailed = true; storageError = "Speicher konnte nicht geladen werden: \(error.localizedDescription). Datei bleibt unverändert: \(storage.url.path). App nach Sicherung/Reparatur neu starten." }
    }
    func save() {
        guard !loadFailed else { return }
        do { try storage.save(state); storageError = "" }
        catch { storageError = "Nicht gespeichert: \(error.localizedDescription). Änderungen sind derzeit nur im Arbeitsspeicher." }
    }
    var outstanding: Int {
        guard !loading, checkedAt != nil else { return max(1, state.run.outstanding([])) }
        return state.run.outstanding(checks)
    }
    var ready: Bool { outstanding == 0 && storageError.isEmpty }
    var canConfirmReady: Bool {
        var candidate = state.run; candidate.confirmations["ready"] = Date()
        return !loading && checkedAt != nil && storageError.isEmpty && candidate.outstanding(checks) == 0
    }
    func setConfirmed(_ id: String, _ value: Bool) {
        if id == "ready", value {
            var candidate = state.run; candidate.confirmations[id] = Date()
            guard candidate.outstanding(checks) == 0, !loading, checkedAt != nil, storageError.isEmpty else { return }
        }
        state.run.confirmations[id] = value ? Date() : nil; save()
    }
    func newRun() {
        let old = state.run
        state.run = ChecklistRun()
        state.run.optionalItems = old.optionalItems
        state.run.customInstructions = old.customInstructions
        checkRevision = UUID(); checks = []; checkedAt = nil; save()
    }
    func profileChanged() { checkRevision = UUID(); checks = []; checkedAt = nil; save() }
    func refresh(completion: ((Bool) -> Void)? = nil) {
        guard !loading, !exportingPDF || completion != nil else { completion?(false); return }
        loading = true
        let profile = state.profile
        let actualPort = companionPort
        let revision = checkRevision
        let runID = state.run.id
        let running = NSWorkspace.shared.runningApplications
        var apps: [String: AppObservation] = [:]
        for (key, _) in MerlinDiagnostics.apps {
            let path = profile.appPaths[key] ?? ""
            let url = URL(fileURLWithPath: path).standardizedFileURL
            let installed = !path.isEmpty && path.hasSuffix(".app") && FileManager.default.fileExists(atPath: path)
            apps[key] = .init(installed: installed, running: installed && running.contains { $0.bundleURL?.standardizedFileURL == url })
        }
        snapshotReader(profile, (1...65535).contains(actualPort) ? actualPort : nil, apps) { snapshot in
            let checks = MerlinDiagnostics.evaluate(snapshot, profile: profile)
            DispatchQueue.main.async {
                self.loading = false
                guard self.state.profile == profile, self.companionPort == actualPort,
                      self.checkRevision == revision, self.state.run.id == runID else {
                    completion?(false); return
                }
                self.checks = checks; self.audioInventory = snapshot.audio ?? []; self.checkedAt = Date()
                completion?(true)
            }
        }
    }
    // Also used by tests without a save dialog. Export always performs a new read-only check.
    func prepareChecklistPDF(completion: @escaping (Result<Data, Error>) -> Void) {
        guard !loading, !exportingPDF else { completion(.failure(ChecklistPDFError.busy)); return }
        exportingPDF = true
        refresh { success in
            defer { self.exportingPDF = false }
            guard success, let checkedAt = self.checkedAt else { completion(.failure(ChecklistPDFError.changed)); return }
            do { completion(.success(try ChecklistPDF.make(state: self.state, checks: self.checks,
                                                          checkedAt: checkedAt, storageError: self.storageError))) }
            catch { completion(.failure(error)) }
        }
    }
    func exportChecklistPDF() {
        guard !loading, !exportingPDF else { message = ChecklistPDFError.busy.localizedDescription; return }
        exportingPDF = true
        // Leave SwiftUI menu tracking before presenting a sheet (also in full screen).
        DispatchQueue.main.async {
            let panel = NSSavePanel(); panel.nameFieldStringValue = "MV-Merlin-Checkliste.pdf"
            panel.allowedContentTypes = [.pdf]
            let selected: (NSApplication.ModalResponse) -> Void = { response in
                self.exportingPDF = false
                guard response == .OK, let url = panel.url else { return }
                self.prepareChecklistPDF { result in
                    do {
                        let data = try result.get(); try data.write(to: url, options: .atomic)
                        self.message = "PDF mit frisch geprüften Statuswerten gespeichert: \(url.path)"
                    } catch { self.message = "PDF-Export fehlgeschlagen: \(error.localizedDescription)" }
                }
            }
            if let window = NSApp.keyWindow ?? NSApp.mainWindow {
                panel.beginSheetModal(for: window, completionHandler: selected)
            } else {
                panel.begin(completionHandler: selected)
            }
        }
    }
    func openApp(_ id: String) {
        guard let path = state.profile.appPaths[id], path.hasSuffix(".app"), FileManager.default.fileExists(atPath: path) else {
            message = "App nicht gefunden. Pfad im Profil prüfen."; return
        }
        NSWorkspace.shared.openApplication(at: URL(fileURLWithPath: path), configuration: NSWorkspace.OpenConfiguration()) { _, error in
            if let error = error { DispatchQueue.main.async { self.message = error.localizedDescription } }
        }
    }
    func report() -> String {
        let run = state.run
        var lines = ["MV-Checkliste: \(run.eventName.isEmpty ? "Ohne Bezeichnung" : run.eventName)",
                     "Durchlauf \(run.id) · Beginn \(run.createdAt.formatted())",
                     "Mikrofonsteuerung: \(state.profile.microphoneControl.rawValue)",
                     ready ? "Bereit für MV" : "Noch \(outstanding) Punkte offen / ungeklärt",
                     "Technischer Prüfzeitpunkt: \(checkedAt?.formatted() ?? "nicht geprüft")"]
        for item in ChecklistItem.all {
            lines.append("\(item.category) | \(item.title) | \(run.required(item) ? "Pflicht" : "Optional") | \(run.confirmations[item.id].map { "manuell bestätigt: \($0.formatted())" } ?? "offen")")
            if let note = run.customInstructions[item.id], !note.isEmpty { lines.append("  Vor Ort: \(note)") }
        }
        lines += checks.map { "\($0.title): \($0.status.rawValue) — \($0.detail)" }
        if !storageError.isEmpty { lines.append(storageError) }
        return lines.joined(separator: "\n")
    }
    func copyReport() {
        NSPasteboard.general.clearContents(); NSPasteboard.general.setString(report(), forType: .string)
        message = "Checkliste mit Zeitstempeln und Diagnosen kopiert."
    }
    func exportReport() { export(Data(report().utf8), name: "MV-Checkliste.txt", type: .plainText) }
    func export(_ data: Data, name: String, type: UTType) {
        let panel = NSSavePanel(); panel.nameFieldStringValue = name; panel.allowedContentTypes = [type]
        guard panel.runModal() == .OK, let url = panel.url else { return }
        do { try data.write(to: url, options: .atomic); message = "Gespeichert: \(url.path)" }
        catch { message = "Export fehlgeschlagen: \(error.localizedDescription)" }
    }
}
struct MerlinRootView: View {
    @StateObject private var model = MerlinModel()
    @AppStorage("companionPort") private var companionPort = 8000
    private let timer = Timer.publish(every: 30, on: .main, in: .common).autoconnect()
    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Image(systemName: "checklist").font(.title)
                VStack(alignment: .leading) {
                    HStack(alignment: .firstTextBaseline, spacing: 10) {
                        Text("MV Medienregie · Merlin").font(.title2).bold()
                        Text("Version \(Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "unbekannt")")
                            .font(.callout).foregroundColor(.secondary).textSelection(.enabled)
                    }
                    Text("Aufbauen, prüfen und gemeinsam startklar werden").foregroundColor(.secondary)
                }
                Spacer()
                Text(model.ready ? "Bereit für MV" : "Noch \(model.outstanding) Punkte offen")
                    .font(.headline).foregroundColor(model.ready ? .green : .orange)
            }.padding(18)
            if !model.storageError.isEmpty { Text(model.storageError).foregroundColor(.red).padding(.horizontal).textSelection(.enabled) }
            TabView {
                MerlinChecklistView(model: model).tabItem { Label("MV-Checkliste", systemImage: "checklist") }
                MerlinStartView(model: model).tabItem { Label("Merlin-Startcheck", systemImage: "stethoscope") }
                ContentView().tabItem { Label("Netzwerk & iPad", systemImage: "qrcode") }
                MerlinPlanView(model: model).tabItem { Label("Übersichtsplan", systemImage: "point.3.connected.trianglepath.dotted") }
            }.padding(10)
            if !model.message.isEmpty {
                HStack { Text(model.message).font(.caption).textSelection(.enabled); Spacer(); Button("Schließen") { model.message = "" } }.padding(10)
            }
        }.frame(minWidth: 950, idealWidth: 1160, minHeight: 740, idealHeight: 900)
            .onAppear { model.refresh() }
            .onReceive(timer) { _ in model.refresh() }
            .onChange(of: model.state.profile) { _ in model.profileChanged() }
            .onChange(of: companionPort) { _ in model.profileChanged() }
    }
}
struct MerlinChecklistView: View {
    @ObservedObject var model: MerlinModel
    @State private var confirmNew = false
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HStack {
                    TextField("Veranstaltungsbezeichnung (optional)", text: $model.state.run.eventName).textFieldStyle(.roundedBorder)
                        .onChange(of: model.state.run.eventName) { _ in model.save() }
                    Button("Neue MV vorbereiten") { confirmNew = true }
                    Button("Jetzt prüfen") { model.refresh() }.disabled(model.loading)
                    Menu(model.exportingPDF ? "PDF-Export läuft …" : "Export") {
                        Button("PDF mit aktuellen Checks …") { model.exportChecklistPDF() }
                            .disabled(model.loading || model.exportingPDF)
                        Button("Prüfliste kopieren") { model.copyReport() }
                        Button("Als Text speichern …") { model.exportReport() }
                    }
                }
                Text("Durchlauf seit \(model.state.run.createdAt.formatted()) · \(model.state.run.confirmations.count) von \(ChecklistItem.all.count) manuell bestätigt")
                    .font(.subheadline).foregroundColor(.secondary)
                ProgressView(value: Double(ChecklistItem.all.filter { model.state.run.confirmations[$0.id] != nil }.count), total: Double(ChecklistItem.all.count))
                Text("Technische Checks bestätigen keine Funktionstests. Jeden Pflichtpunkt vor dieser Veranstaltung selbst ausführen und abhaken. Prüfungen erfolgen auch alle 30 Sekunden; aktuelle Fehler warnen zusätzlich, ohne Häkchen zu löschen.")
                    .font(.callout).foregroundColor(.secondary)
                ForEach(ChecklistItem.categories, id: \.self) { category in
                    let items = ChecklistItem.all.filter { $0.category == category }
                    let done = items.filter { model.state.run.confirmations[$0.id] != nil }.count
                    GroupBox {
                        VStack(alignment: .leading, spacing: 12) {
                            HStack { Text(category).font(.headline); Spacer(); Text("\(done) von \(items.count) erledigt").foregroundColor(.secondary) }
                            ProgressView(value: Double(done), total: Double(items.count))
                            ForEach(items) { item in
                                checklistRow(item)
                                if item.id != items.last?.id { Divider() }
                            }
                        }.padding(8)
                    }
                }
            }.padding(18)
        }.alert("Neue MV vorbereiten?", isPresented: $confirmNew) {
            Button("Abbrechen", role: .cancel) {}
            Button("Neuen Durchlauf beginnen") { model.newRun(); model.refresh() }
        } message: { Text("Die bisherigen Bestätigungen werden zurückgesetzt. Für die Dokumentation vorher exportieren. Profil, Plan und angepasste Anweisungen bleiben erhalten.") }
    }
    private func checklistRow(_ item: ChecklistItem) -> some View {
        let date = model.state.run.confirmations[item.id]
        let relevant = model.checks.filter { item.checks.contains($0.id) }
        let failed = relevant.filter { $0.status == .failed }
        return VStack(alignment: .leading, spacing: 6) {
            Toggle(isOn: Binding(get: { date != nil }, set: { model.setConfirmed(item.id, $0) })) {
                HStack { Text(item.title).bold(); Spacer(); Text(model.state.run.required(item) ? "Pflicht" : "Optional").font(.caption).foregroundColor(.secondary) }
            }.toggleStyle(.checkbox)
                .disabled(item.id == "ready" && date == nil && !model.canConfirmReady)
            if item.id == "ready" && date == nil && !model.canConfirmReady {
                Text("Zuerst alle weiteren Pflichtpunkte bestätigen und aktuelle technische Fehler klären.").font(.caption).foregroundColor(.orange)
            }
            Text(date.map { "Erledigt / manuell bestätigt · \($0.formatted())" } ?? "Offen · Funktionstest manuell durchführen")
                .font(.caption).foregroundColor(date == nil ? .secondary : .primary)
            if !failed.isEmpty { Text("Fehler: " + failed.map(\.title).joined(separator: ", ") + ". Im Startcheck prüfen.").foregroundColor(.red).font(.callout) }
            if !item.checks.isEmpty && relevant.isEmpty { Text("Technik: nicht geprüft").font(.caption).foregroundColor(.orange) }
            if !relevant.isEmpty && failed.isEmpty {
                Text(relevant.allSatisfy { $0.status == .checked } ? "Technik: automatisch überprüft · Funktionstest separat bestätigen" : "Technik: nicht prüfbar · manuell kontrollieren")
                    .font(.caption).foregroundColor(.secondary)
            }
            DisclosureGroup("Anleitung und Anpassung") {
                VStack(alignment: .leading, spacing: 8) {
                    Text(item.help).textSelection(.enabled)
                    TextField("Zusätzliche Anweisung / Hardwaredetail vor Ort", text: Binding(get: { model.state.run.customInstructions[item.id] ?? "" }, set: { model.state.run.customInstructions[item.id] = $0; model.save() }))
                    if !item.category.hasPrefix("F") {
                        Toggle("Optional / in diesem Aufbau nicht verwendet", isOn: Binding(get: { model.state.run.optionalItems.contains(item.id) }, set: {
                            if $0 { model.state.run.optionalItems.insert(item.id) } else { model.state.run.optionalItems.remove(item.id) }; model.save()
                        }))
                    }
                }.padding(6)
            }.font(.callout)
        }
    }
}
struct MerlinStartView: View {
    @ObservedObject var model: MerlinModel
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HStack {
                    Text("Lesender Startcheck").font(.title2).bold(); Spacer()
                    Button(model.loading ? "Prüfung läuft …" : "Jetzt prüfen") { model.refresh() }.disabled(model.loading)
                }
                Text("Gewählte Mikrofonsteuerung: \(model.state.profile.microphoneControl.rawValue). Andere Variante optional. App- und Portchecks bestätigen keine Companion-Connection und keinen Teams-Mikrofonstatus.")
                if let date = model.checkedAt { Text("Prüfzeitpunkt: \(date.formatted())").foregroundColor(.secondary) }
                if model.checks.isEmpty { Text("Noch nicht geprüft. Profil ergänzen und Jetzt prüfen wählen.").foregroundColor(.orange) }
                ForEach(model.checks) { check in
                    HStack(alignment: .top, spacing: 10) {
                        Image(systemName: check.status == .checked ? "checkmark.circle" : check.status == .failed ? "exclamationmark.triangle" : "questionmark.circle")
                            .foregroundColor(check.status == .checked ? .green : check.status == .failed ? .red : .orange)
                        VStack(alignment: .leading, spacing: 4) {
                            Text(check.title + " · " + check.status.rawValue).bold()
                            Text(check.detail).font(.callout).foregroundColor(.secondary).textSelection(.enabled)
                        }; Spacer()
                        if MerlinDiagnostics.apps.contains(where: { $0.0 == check.id }) { Button("Öffnen") { model.openApp(check.id) } }
                    }.padding(9).background(Color.primary.opacity(0.035)).cornerRadius(8)
                }
                HStack {
                    Button("Companion-Verwaltung öffnen") {
                        let port = UserDefaults.standard.integer(forKey: "companionPort")
                        guard (port == 0 || (1...65535).contains(port)), let url = URL(string: "http://127.0.0.1:\(port == 0 ? 8000 : port)/") else { return }
                        NSWorkspace.shared.open(url)
                    }
                    Button("Bluetooth-Einstellungen") { if let url = URL(string: "x-apple.systempreferences:com.apple.Bluetooth") { NSWorkspace.shared.open(url) } }
                }
                profile
            }.padding(18)
        }
    }
    private var profile: some View {
        GroupBox("Merlin-Profil · lokal gespeichert") {
            VStack(alignment: .leading, spacing: 12) {
                Picker("Mikrofonsteuerung", selection: $model.state.profile.microphoneControl) {
                    ForEach(MicrophoneControl.allCases) { Text($0.rawValue).tag($0) }
                }
                Text("MuteDeck ist bevorzugt zu erproben; bis zum bestätigten Praxistest bleibt Listener der Fallback. Der Wechsel ändert nur dieses Prüfprofil, keine Companion-Tasten.").font(.caption).foregroundColor(.secondary)
                field("ATEM-Adresse", text: $model.state.profile.atemHost)
                field("BlackHole-Ausgabe (exakter Name)", text: $model.state.profile.blackHoleName)
                field("JBL Bluetooth-Name (exakt)", text: $model.state.profile.speakerName)
                field("USB-Funkmikrofoneingang (exakter Name)", text: $model.state.profile.usbMicrophoneName)
                Text("Erkannte Audioeingänge: " + model.audioInventory.filter(\.input).map { $0.name + ($0.usb ? " [USB]" : "") }.joined(separator: ", "))
                    .font(.caption).textSelection(.enabled)
                field("MuteDeck-Host", text: $model.state.profile.muteDeckHost)
                field("MuteDeck-Port (TCP-Prüfung)", text: $model.state.profile.muteDeckPort)
                ForEach(MerlinDiagnostics.apps, id: \.0) { key, title in
                    field(title + " · App-Pfad", text: Binding(get: { model.state.profile.appPaths[key] ?? "" }, set: { model.state.profile.appPaths[key] = $0 }))
                }
                Text("Berechtigungen: Die App liest Geräte, Bluetooth und lokales Netzwerk; Systemdialoge ggf. erlauben. Bedienungshilfen für Listener/MuteDeck separat in macOS prüfen. Diese App benötigt keine Mikrofonaufnahme und steuert weder Mute noch Routing.")
                    .font(.caption).foregroundColor(.secondary)
            }.padding(8)
        }
    }
    private func field(_ title: String, text: Binding<String>) -> some View {
        HStack { Text(title).frame(width: 290, alignment: .leading); TextField(title, text: text).textFieldStyle(.roundedBorder) }
    }
}
struct PlanPreview: View {
    let plan: WiringPlan; let control: MicrophoneControl
    let pageIndex: Int
    var body: some View {
        let pages = PlanDrawing.pages(plan, control: control)
        let page = pages[min(max(0, pageIndex), pages.count-1)]
        if let image = NSImage(data: page.dataWithPDF(inside: page.bounds)) {
            Image(nsImage: image).resizable().aspectRatio(contentMode: .fit)
                .accessibilityLabel(pageIndex == 0 ? "Übersichtsplan, Seite 1" : "Geräte- und Kabelliste, Seite \(pageIndex+1)")
        }
    }
}
struct MerlinPlanView: View {
    @ObservedObject var model: MerlinModel
    @State private var previewPage = 0
    @State private var draft = ""
    @State private var editing = false
    @State private var error = ""
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                HStack {
                    Text("Geräte- und Verkabelungsplan").font(.title2).bold(); Spacer()
                    Button("PDF ausgeben …") {
                        do { model.export(try PlanDrawing.pdf(model.state.plan, control: model.state.profile.microphoneControl), name: "MV-Merlin-Uebersichtsplan.pdf", type: .pdf) }
                        catch { self.error = error.localizedDescription }
                    }
                    Menu("Plan bearbeiten") {
                        Button("JSON bearbeiten") { draft = model.state.plan.json; editing = true }
                        Button("JSON importieren …") { importPlan() }
                        Button("JSON exportieren …") { model.export(Data(model.state.plan.json.utf8), name: "MV-Merlin-Plan.json", type: .json) }
                    }
                }
                Text("Vorlage mit Geräten, Signalwegen und Materialliste. Positionen und Beschriftungen sind ergänzbar. Änderungen am Plan verändern keine Geräte. PDF enthält den Plan und automatisch umbrochene Materialseiten.").foregroundColor(.secondary)
                let pageCount = PlanDrawing.pages(model.state.plan, control: model.state.profile.microphoneControl).count
                Picker("Vorschauseite", selection: $previewPage) {
                    Text("Seite 1 · Übersichtsplan").tag(0)
                    ForEach(1..<pageCount, id: \.self) { index in
                        Text("Seite \(index+1) · Geräte und Kabelliste").tag(index)
                    }
                }.pickerStyle(.segmented)
                Text("PDF ausgeben speichert immer alle \(pageCount) Seiten einschließlich der Kabelliste.")
                    .font(.caption).foregroundColor(.secondary)
                PlanPreview(plan: model.state.plan, control: model.state.profile.microphoneControl, pageIndex: min(previewPage, pageCount-1)).frame(height: 620)
                    .onChange(of: pageCount) { count in previewPage = min(previewPage, count-1) }
                if !error.isEmpty { Text(error).foregroundColor(.red).textSelection(.enabled) }
                if editing {
                    Text("Planmodell bearbeiten").font(.headline)
                    Text("nodes: Geräte mit ID, Titel, Detail, Material, x/y, Breite/Höhe und kind. links: Kennung, from/to-Geräte-ID, Beschriftung, kind, optionale Linienpunkte und labelPosition für die Beschriftung. Arten: video, usb, audio, virtual, wifi. Zeichenfläche 1260 × 890; Gerätebereich y 105–750. Für weitere Geräte Positionen und Linien anpassen; PDF danach visuell prüfen.").font(.callout)
                    TextEditor(text: $draft).font(.system(.caption, design: .monospaced)).frame(height: 380).border(Color.secondary)
                    HStack {
                        Button("Validieren und übernehmen") {
                            do { model.state.plan = try WiringPlan.parse(draft); model.save(); error = ""; editing = false }
                            catch { self.error = error.localizedDescription }
                        }
                        Button("Abbrechen") { editing = false; error = "" }
                    }
                }
            }.padding(18)
        }
    }
    private func importPlan() {
        let panel = NSOpenPanel(); panel.allowedContentTypes = [.json]; panel.allowsMultipleSelection = false
        guard panel.runModal() == .OK, let url = panel.url else { return }
        do {
            let values = try url.resourceValues(forKeys: [.fileSizeKey])
            guard (values.fileSize ?? Int.max) <= 512_000 else { throw PlanError.invalid }
            draft = try String(contentsOf: url, encoding: .utf8)
            _ = try WiringPlan.parse(draft); editing = true; error = ""
        } catch { self.error = error.localizedDescription }
    }
}
