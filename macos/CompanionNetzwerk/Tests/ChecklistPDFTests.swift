import XCTest
import PDFKit
import CoreGraphics
@testable import CompanionNetwork

final class ChecklistPDFTests: XCTestCase {
    private func storage() -> MerlinStorage {
        .init(url: FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString).appendingPathComponent("state.json"))
    }
    @MainActor func testPDFKeepsManualConfirmationsFieldsAndTechnicalFailures() throws {
        var state = MerlinState()
        state.run.eventName = "MV mit Umlauten: Grüße"
        state.run.confirmations["power"] = Date(timeIntervalSince1970: 12345)
        state.run.customInstructions["receiver"] = "USB-Empfänger vor Ort prüfen"
        state.run.optionalItems = ["projector"]
        var snapshot = MerlinSnapshot(); snapshot.atem = false
        let checks = MerlinDiagnostics.evaluate(snapshot, profile: state.profile)
        let data = try ChecklistPDF.make(state: state, checks: checks, checkedAt: Date(timeIntervalSince1970: 123456))
        let document = try XCTUnwrap(PDFDocument(data: data))
        if let folder = ProcessInfo.processInfo.environment["MERLIN_CHECKLIST_TEST_OUTPUT"] {
            let url = URL(fileURLWithPath: folder); try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
            try data.write(to: url.appendingPathComponent("checklist-native-test.pdf"))
        }
        let widgets = (0..<document.pageCount).flatMap { document.page(at: $0)!.annotations }
        let catalog = try XCTUnwrap(document.documentRef?.catalog)
        var form: CGPDFDictionaryRef?
        XCTAssertTrue(CGPDFDictionaryGetDictionary(catalog, "AcroForm", &form), "Canonical form tree must exist for other PDF readers")
        var fieldArray: CGPDFArrayRef?
        XCTAssertTrue(CGPDFDictionaryGetArray(try XCTUnwrap(form), "Fields", &fieldArray))
        XCTAssertEqual(CGPDFArrayGetCount(try XCTUnwrap(fieldArray)), widgets.count)
        let buttons = widgets.filter { $0.fieldName?.hasPrefix("check_") == true }
        XCTAssertEqual(buttons.count, 24)
        XCTAssertEqual(Set(widgets.compactMap(\.fieldName)).count, widgets.count)
        XCTAssertEqual(buttons.first { $0.fieldName == "check_power" }?.buttonWidgetState, .onState)
        XCTAssertEqual(buttons.first { $0.fieldName == "check_receiver" }?.buttonWidgetState, .offState)
        XCTAssertEqual(widgets.first { $0.fieldName == "event" }?.widgetStringValue, state.run.eventName)
        let text = try XCTUnwrap(document.string)
        for label in ["FEHLER", "ATEM-Adresse", "Manuell bestätigt", "USB-Empfänger vor Ort prüfen", "(optional)", "Momentaufnahme"] { XCTAssertTrue(text.contains(label), label) }
        XCTAssertFalse(text.contains("Bereit für MV (Stand der Prüfung)"))
        for index in 0..<document.pageCount {
            let page = document.page(at: index)!
            for annotation in page.annotations { XCTAssertTrue(page.bounds(for: .mediaBox).contains(annotation.bounds)) }
        }
        let receiver = try XCTUnwrap(buttons.first { $0.fieldName == "check_receiver" })
        receiver.buttonWidgetState = .onState
        let reopened = try XCTUnwrap(PDFDocument(data: try XCTUnwrap(document.dataRepresentation())))
        let saved = (0..<reopened.pageCount).flatMap { reopened.page(at: $0)!.annotations }
        XCTAssertEqual(saved.first { $0.fieldName == "check_receiver" }?.buttonWidgetState, .onState)
    }
    @MainActor func testFormRegistrationDoesNotDuplicateFieldsAndRejectsInvalidInput() throws {
        let data = try ChecklistPDF.make(state: MerlinState(), checks: [], checkedAt: Date())
        XCTAssertEqual(try PDFFormRegistry.register(in: data), data)
        XCTAssertThrowsError(try PDFFormRegistry.register(in: Data("not a PDF".utf8)))
    }
    @MainActor func testLongLocalInstructionsPaginateWithoutLosingChecks() throws {
        var state = MerlinState()
        state.run.customInstructions["power"] = String(repeating: "Zusätzliche Anweisung für den Aufbau. ", count: 250) + "ENDE-DER-ANWEISUNG"
        let normal = try XCTUnwrap(PDFDocument(data: ChecklistPDF.make(state: MerlinState(), checks: [], checkedAt: Date())))
        let document = try XCTUnwrap(PDFDocument(data: ChecklistPDF.make(state: state, checks: [], checkedAt: Date())))
        XCTAssertGreaterThan(document.pageCount, normal.pageCount)
        XCTAssertTrue(document.string?.contains("ENDE-DER-ANWEISUNG") == true)
        XCTAssertEqual((0..<document.pageCount).flatMap { document.page(at: $0)!.annotations }.filter { $0.fieldName?.hasPrefix("check_") == true }.count, 24)
        XCTAssertTrue(document.string?.contains("keine technischen Ergebnisse") == true)
    }
    @MainActor func testExportUsesFreshResultsAndDoesNotMutateManualRun() async throws {
        let local = storage(); defer { try? FileManager.default.removeItem(at: local.url.deletingLastPathComponent()) }
        var calls = 0
        let model = MerlinModel(storage: local, snapshotReader: { _, _, _, done in
            calls += 1
            var snapshot = MerlinSnapshot(); snapshot.atem = false; done(snapshot)
        })
        model.state.run.confirmations["power"] = Date(timeIntervalSince1970: 77)
        let original = model.state.run
        model.checks = [.init(id: "atem", title: "VERALTETER-STATUS", status: .checked, detail: "")]
        model.checkedAt = .distantPast
        let started = Date()
        let completion = expectation(description: "fresh PDF")
        var output: Result<Data, Error>?
        model.prepareChecklistPDF { output = $0; completion.fulfill() }
        await fulfillment(of: [completion], timeout: 5)
        XCTAssertEqual(calls, 1)
        XCTAssertEqual(model.state.run, original)
        XCTAssertTrue(try XCTUnwrap(model.checkedAt) >= started)
        XCTAssertEqual(model.checks.first { $0.id == "atem" }?.status, .failed)
        XCTAssertFalse(model.exportingPDF)
        let pdf = try XCTUnwrap(PDFDocument(data: try XCTUnwrap(output).get()))
        XCTAssertFalse(pdf.string?.contains("VERALTETER-STATUS") == true)
        XCTAssertTrue(pdf.string?.contains("FEHLER") == true)
    }
    @MainActor func testProfileChangedAndChangedBackRejectsPendingPDF() async throws {
        let local = storage(); defer { try? FileManager.default.removeItem(at: local.url.deletingLastPathComponent()) }
        var deliver: ((MerlinSnapshot) -> Void)?
        let model = MerlinModel(storage: local, snapshotReader: { _, _, _, done in deliver = done })
        let completion = expectation(description: "reject stale PDF")
        var output: Result<Data, Error>?
        model.prepareChecklistPDF { output = $0; completion.fulfill() }
        let original = model.state.profile.atemHost
        model.state.profile.atemHost = "192.0.2.6"; model.profileChanged()
        model.state.profile.atemHost = original; model.profileChanged()
        try XCTUnwrap(deliver)(MerlinSnapshot())
        await fulfillment(of: [completion], timeout: 3)
        XCTAssertThrowsError(try XCTUnwrap(output).get())
        XCTAssertNil(model.checkedAt)
        XCTAssertTrue(model.checks.isEmpty)
        XCTAssertFalse(model.exportingPDF)
    }
    @MainActor func testNewRunRejectsPendingExportAndDuplicateDoesNotStartAnotherCheck() async throws {
        let local = storage(); defer { try? FileManager.default.removeItem(at: local.url.deletingLastPathComponent()) }
        var deliver: ((MerlinSnapshot) -> Void)?; var calls = 0
        let model = MerlinModel(storage: local, snapshotReader: { _, _, _, done in calls += 1; deliver = done })
        let completion = expectation(description: "reject old run")
        var output: Result<Data, Error>?
        model.prepareChecklistPDF { output = $0; completion.fulfill() }
        model.prepareChecklistPDF { result in
            if case .success = result { XCTFail("Duplicate export must be rejected") }
        }
        model.newRun()
        try XCTUnwrap(deliver)(MerlinSnapshot())
        await fulfillment(of: [completion], timeout: 3)
        XCTAssertEqual(calls, 1)
        XCTAssertThrowsError(try XCTUnwrap(output).get())
        XCTAssertNil(model.checkedAt)
    }
}
