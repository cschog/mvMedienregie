import XCTest
import PDFKit
@testable import CompanionNetwork

final class MerlinTests: XCTestCase {
    func testMissingAppsAndDevicesNeverBecomeGreen() {
        let empty = MerlinDiagnostics.evaluate(MerlinSnapshot(), profile: MerlinProfile())
        XCTAssertEqual(empty.first { $0.id == "listener" }?.status, .notChecked)
        XCTAssertEqual(empty.first { $0.id == "usbMic" }?.status, .manual)
        var snapshot = MerlinSnapshot()
        for (key, _) in MerlinDiagnostics.apps { snapshot.apps[key] = .init(installed: false, running: false) }
        snapshot.audio = []; snapshot.connectedBluetooth = []; snapshot.externalDisplays = 0
        snapshot.atem = false; snapshot.companionPort = false; snapshot.muteDeckPort = false
        let checks = MerlinDiagnostics.evaluate(snapshot, profile: MerlinProfile())
        for id in ["obs", "teams", "micControl", "jbl", "blackhole", "display", "wifi", "atem", "companionPort"] {
            XCTAssertEqual(checks.first { $0.id == id }?.status, .failed, id)
        }
        for id in ["routingState", "obsState", "meetingState"] { XCTAssertEqual(checks.first { $0.id == id }?.status, .manual) }
    }
    func testListenerFallbackDoesNotRequireMuteDeck() {
        var snapshot = MerlinSnapshot()
        snapshot.apps["listener"] = .init(installed: true, running: true)
        snapshot.apps["mutedeck"] = .init(installed: false, running: false)
        snapshot.muteDeckPort = false
        var profile = MerlinProfile()
        XCTAssertEqual(MerlinDiagnostics.evaluate(snapshot, profile: profile).first { $0.id == "micControl" }?.status, .checked)
        profile.microphoneControl = .muteDeck
        XCTAssertEqual(MerlinDiagnostics.evaluate(snapshot, profile: profile).first { $0.id == "micControl" }?.status, .failed)
    }
    func testUSBInputAndBluetoothAreCheckedByExactDeviceIdentity() {
        var profile = MerlinProfile(); profile.usbMicrophoneName = "Receiver"
        var s = MerlinSnapshot()
        s.audio = [.init(name: "Receiver", input: true, output: false, usb: false)]
        s.connectedBluetooth = ["JBL Charge 5"]
        var checks = MerlinDiagnostics.evaluate(s, profile: profile)
        XCTAssertEqual(checks.first { $0.id == "usbMic" }?.status, .failed)
        XCTAssertEqual(checks.first { $0.id == "jbl" }?.status, .failed)
        s.audio = [.init(name: "Receiver", input: true, output: false, usb: true)]
        s.connectedBluetooth = [profile.speakerName]
        checks = MerlinDiagnostics.evaluate(s, profile: profile)
        XCTAssertEqual(checks.first { $0.id == "usbMic" }?.status, .checked)
        XCTAssertEqual(checks.first { $0.id == "jbl" }?.status, .checked)
    }
    func testReadinessRequiresManualTestsAndCurrentChecks() {
        var run = ChecklistRun()
        let keys = Set(ChecklistItem.all.flatMap(\.checks))
        var checks = keys.map { Diagnostic(id: $0, title: $0, status: .checked, detail: "Test") }
        XCTAssertGreaterThan(run.outstanding(checks), 0)
        for item in ChecklistItem.all { run.confirmations[item.id] = Date() }
        XCTAssertEqual(run.outstanding(checks), 0)
        checks.removeAll { $0.id == "micControl" }
        XCTAssertGreaterThan(run.outstanding(checks), 0)
        checks.append(.init(id: "micControl", title: "Listener", status: .failed, detail: "offline"))
        XCTAssertGreaterThan(run.outstanding(checks), 0)
        XCTAssertEqual(run.confirmations.count, ChecklistItem.all.count, "Connection loss must not erase manual history")
        checks.removeAll { $0.id == "micControl" }
        checks.append(.init(id: "micControl", title: "Listener", status: .manual, detail: "manual"))
        XCTAssertEqual(run.outstanding(checks), 0, "Confirmed manual tests may resolve genuinely unqueryable state")
    }
    func testOptionalEquipmentDoesNotBlockButFinalTestsStayRequired() {
        var run = ChecklistRun()
        for item in ChecklistItem.all { run.confirmations[item.id] = Date() }
        let checks = Set(ChecklistItem.all.flatMap(\.checks)).map { Diagnostic(id: $0, title: $0, status: .checked, detail: "") }
        run.confirmations["projector"] = nil; run.optionalItems.insert("projector")
        XCTAssertEqual(run.outstanding(checks), 0)
        run.optionalItems.insert("participant"); run.confirmations["participant"] = nil
        XCTAssertGreaterThan(run.outstanding(checks), 0)
    }
    func testProfileRunAndPlanPersistAndNewRunOnlyResetsProgress() throws {
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: folder) }
        let storage = MerlinStorage(url: folder.appendingPathComponent("state.json"))
        var state = MerlinState(); state.profile.microphoneControl = .muteDeck
        state.profile.atemHost = "192.0.2.7"; state.run.eventName = "Test-MV"
        state.run.confirmations["power"] = Date(timeIntervalSince1970: 12345)
        state.run.optionalItems = ["projector"]; state.run.customInstructions["power"] = "Hub A"
        state.plan.title = "Angepasster Plan"
        try storage.save(state)
        let loaded = try storage.load()
        XCTAssertEqual(loaded.profile, state.profile); XCTAssertEqual(loaded.run, state.run)
        XCTAssertEqual(loaded.plan.title, "Angepasster Plan")
        let model = MerlinModel(storage: storage); model.newRun()
        XCTAssertNotEqual(model.state.run.id, loaded.run.id)
        XCTAssertTrue(model.state.run.confirmations.isEmpty)
        XCTAssertEqual(model.state.profile, loaded.profile)
        XCTAssertEqual(model.state.plan.title, loaded.plan.title)
        XCTAssertEqual(model.state.run.customInstructions, loaded.run.customInstructions)
        XCTAssertEqual(model.state.run.optionalItems, loaded.run.optionalItems)
    }
    func testCorruptStorageIsNotOverwrittenAndCannotBeReady() throws {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: url) }
        let corrupt = Data("not json".utf8); try corrupt.write(to: url)
        let model = MerlinModel(storage: .init(url: url))
        XCTAssertFalse(model.storageError.isEmpty); XCTAssertFalse(model.ready)
        model.setConfirmed("power", true); model.newRun(); model.save()
        XCTAssertEqual(try Data(contentsOf: url), corrupt)
    }
    func testFinalConfirmationIsGuardedAndProfileChangesInvalidateChecks() throws {
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: folder) }
        let model = MerlinModel(storage: .init(url: folder.appendingPathComponent("state.json")))
        model.setConfirmed("ready", true)
        XCTAssertNil(model.state.run.confirmations["ready"])
        for item in ChecklistItem.all where item.id != "ready" { model.setConfirmed(item.id, true) }
        model.checks = Set(ChecklistItem.all.flatMap(\.checks)).map { .init(id: $0, title: $0, status: .checked, detail: "") }
        model.checkedAt = Date()
        XCTAssertTrue(model.canConfirmReady)
        model.setConfirmed("ready", true); XCTAssertTrue(model.ready)
        model.profileChanged(); XCTAssertFalse(model.ready)
        XCTAssertNotNil(model.state.run.confirmations["ready"])
        XCTAssertTrue(model.report().contains("nicht geprüft"))
    }
    @MainActor func testMaterialAdditionsPaginate() throws {
        var plan = WiringPlan.example
        plan.nodes.append(.init(id: "EX1", title: "Zubehör", detail: "Optional", material: "Test", x: 300, y: 450))
        plan.links.append(.init(id: "EX2", from: "EX1", to: "G5", label: "Verbindung", kind: "usb"))
        let pdf = try XCTUnwrap(PDFDocument(data: PlanDrawing.pdf(plan, control: .listener)))
        XCTAssertEqual(pdf.pageCount, 3)
        XCTAssertTrue(pdf.string?.contains("EX2") == true)
    }
    func testPlanRoundTripAndValidation() throws {
        let plan = try WiringPlan.parse(WiringPlan.example.json)
        XCTAssertEqual(plan.nodes.count, 13)
        XCTAssertTrue(plan.links.contains { $0.from == "G8" && $0.to == "G5" })
        XCTAssertFalse(plan.nodes.contains { $0.id == "G9" })
        var invalid = plan; invalid.nodes.append(plan.nodes[0]); XCTAssertThrowsError(try invalid.validate())
        invalid = plan; invalid.links[0].to = "missing"; XCTAssertThrowsError(try invalid.validate())
        invalid = plan; invalid.nodes[0].x = -2; XCTAssertThrowsError(try invalid.validate())
        invalid = plan; invalid.nodes[0].width = .infinity; XCTAssertThrowsError(try invalid.validate())
        XCTAssertThrowsError(try WiringPlan.parse("{}"))
    }
    @MainActor func testPDFContainsCorrectSignalPathsAndSelectedControl() throws {
        let data = try PlanDrawing.pdf(.example, control: .muteDeck)
        let pdf = try XCTUnwrap(PDFDocument(data: data))
        XCTAssertEqual(pdf.pageCount, 2)
        let cablePage = try XCTUnwrap(pdf.page(at: 1)?.string)
        XCTAssertTrue(cablePage.contains("Kabelliste"))
        for link in WiringPlan.example.links {
            XCTAssertTrue(cablePage.contains(link.id), "Kabelliste fehlt: \(link.id)")
            XCTAssertTrue(cablePage.contains(link.label), "Kabelbeschriftung fehlt: \(link.label)")
        }
        let text = try XCTUnwrap(pdf.string)
        for label in ["MuteDeck", "OBS", "BlackHole", "G8", "Funkmikrofone", "USB", "WLAN"] { XCTAssertTrue(text.contains(label), label) }
        if let folder = ProcessInfo.processInfo.environment["MERLIN_TEST_OUTPUT"] {
            let url = URL(fileURLWithPath: folder)
            try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
            try PlanDrawing.pdf(.example, control: .listener).write(to: url.appendingPathComponent("MV-Merlin-Uebersichtsplan.pdf"))
            try WiringPlan.example.json.write(to: url.appendingPathComponent("MV-Merlin-Plan.json"), atomically: true, encoding: .utf8)
        }
    }
    func testWiFiPreferredOverATEMDefaultAndInterfaceSurvivesIPChange() {
        let lan = NetworkAddress(name: "en7", ip: "192.0.2.2")
        let wifi = NetworkAddress(name: "en0", ip: "198.51.100.2")
        XCTAssertEqual(NetworkSelection.choose([lan, wifi], previousID: "", preferredInterface: nil, wifiInterfaces: ["en0"], defaultInterface: "en7"), wifi)
        XCTAssertEqual(NetworkSelection.choose([lan, wifi], previousID: "", preferredInterface: "en7", wifiInterfaces: ["en0"], defaultInterface: "en0"), lan)
        XCTAssertEqual(NetworkSelection.choose([wifi], previousID: "en0-old-ip", preferredInterface: "en0", wifiInterfaces: [], defaultInterface: ""), wifi)
        XCTAssertNil(NetworkSelection.choose([], previousID: "", preferredInterface: nil, wifiInterfaces: [], defaultInterface: ""))
    }
    func testUntrustedHostCannotBecomeCommandOption() {
        for host in ["-f", "", "host name", "host;echo", "$(whoami)", "http://host"] { XCTAssertFalse(NativeInventory.validHost(host)) }
        for host in ["localhost", "192.0.2.3", "merlin.local"] { XCTAssertTrue(NativeInventory.validHost(host)) }
    }
}
