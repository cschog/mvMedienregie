import XCTest
import AppKit
@testable import CompanionNetwork

final class CompanionConnectionTests: XCTestCase {
    private func address(_ input: String, host: String = "192.0.2.42",
                         port: String = "8000", mode: ControlMode = .emulator) throws -> URL {
        try ControlAddress.make(host: host, portText: port, mode: mode,
                                tabletPath: input, emulatorAddress: input)
    }

    func testTabletCompatibility() throws {
        XCTAssertEqual(try address("/tablet", mode: .tablet).absoluteString, "http://192.0.2.42:8000/tablet")
        XCTAssertEqual(try address("tablet", mode: .tablet).path, "/tablet")
        XCTAssertThrowsError(try address("", mode: .tablet))
        for path in ["/", "/admin", "/connections", "/buttons", "/surfaces", "/emulator"] {
            XCTAssertThrowsError(try address(path, mode: .tablet))
        }
    }

    func testConfirmedCompanion515URL() throws {
        // Same route and ID shape as the browser-confirmed URL; no personal configuration.
        let url = try address("http://127.0.0.1:8000/emulator/ExampleConfirmedID")
        XCTAssertEqual(url.absoluteString, "http://192.0.2.42:8000/emulator/ExampleConfirmedID")
    }

    func testPreservesEscapingQueryFragmentAndScheme() throws {
        let suffix = "/emulator/A%2FB?name=Saal%20A&key=a%2Bb&key=c#page%202"
        XCTAssertEqual(try address("https://merlin.local:9999" + suffix, port: "8888").absoluteString,
                       "https://192.0.2.42:8888" + suffix)
        XCTAssertEqual(try address(suffix, host: "merlin.local").absoluteString,
                       "http://merlin.local:8000" + suffix)
    }

    func testInvalidAddressesAndPortsDoNotProduceQRTargets() {
        for value in ["", "emulator:abc", "abc", "//host/emulator/a", "ftp://host/a",
                      "https:///emulator/a", "http://user:pass@host/a", "http://host:99999/a",
                      "/emulator/a b", "http://host\\evil/a"] {
            XCTAssertThrowsError(try address(value), value)
        }
        for port in ["", "abc", "0", "-1", "65536"] {
            XCTAssertThrowsError(try address("/tablet", port: port, mode: .tablet), port)
        }
        XCTAssertNoThrow(try address("/emulator/a", port: "65535"))
    }

    func testSelectedURLFollowsModeInterfacePortAndMissingNetwork() throws {
        let model = NetworkModel(monitorNetwork: false)
        model.portText = "8000"
        model.pathText = "/tablet"
        model.emulatorAddress = "http://127.0.0.1:8000/emulator/test-id?layout=wide"
        model.addresses = [NetworkAddress(name: "en0", ip: "192.0.2.1"),
                           NetworkAddress(name: "en1", ip: "198.51.100.2")]
        model.selectedID = model.addresses[0].id
        model.mode = .tablet
        XCTAssertEqual(model.controlURL?.absoluteString, "http://192.0.2.1:8000/tablet")
        model.mode = .emulator
        XCTAssertEqual(model.controlURL?.absoluteString, "http://192.0.2.1:8000/emulator/test-id?layout=wide")
        model.selectedID = model.addresses[1].id
        model.portText = "9000"
        XCTAssertEqual(model.controlURL?.absoluteString, "http://198.51.100.2:9000/emulator/test-id?layout=wide")
        XCTAssertNotNil(QRCode.image(try XCTUnwrap(model.controlURL).absoluteString))
        model.emulatorAddress = ""
        XCTAssertNil(model.controlURL)
        XCTAssertNotNil(model.addressError)
        model.mode = .tablet
        XCTAssertEqual(model.controlURL?.path, "/tablet")
        model.portText = "invalid"
        XCTAssertNil(model.controlURL)
        model.addresses = []
        XCTAssertNil(model.controlURL)
    }
}

private final class StubProtocol: URLProtocol {
    static var status = 200
    static var requestedURL: URL?
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        Self.requestedURL = request.url
        if Self.status == 0 {
            client?.urlProtocol(self, didFailWithError: URLError(.cannotConnectToHost))
        } else {
            client?.urlProtocol(self, didReceive: HTTPURLResponse(url: request.url!, statusCode: Self.status,
                                                               httpVersion: nil, headerFields: nil)!,
                                cacheStoragePolicy: .notAllowed)
            client?.urlProtocolDidFinishLoading(self)
        }
    }
    override func stopLoading() {}
}

final class WebCheckTests: XCTestCase {
    func testSelectedURLAndHTTPFailures() async throws {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [StubProtocol.self]
        let session = URLSession(configuration: config)
        defer { session.invalidateAndCancel() }
        let url = try XCTUnwrap(URL(string: "http://192.0.2.3:9000/emulator/test?q=one%20two"))
        for (code, expected) in [(200, WebCheck.reachable), (404, .httpError(404)),
                                 (503, .httpError(503)), (0, .unavailable)] {
            StubProtocol.status = code
            let result = await WebCheck.check(url, session: session)
            XCTAssertEqual(result, expected)
            XCTAssertEqual(StubProtocol.requestedURL, url)
        }
    }
}
