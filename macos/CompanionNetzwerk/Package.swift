// swift-tools-version: 5.7
import PackageDescription

let package = Package(
    name: "CompanionNetzwerk",
    platforms: [.macOS(.v13)],
    products: [.library(name: "CompanionNetwork", targets: ["CompanionNetwork"])],
    targets: [
        .target(name: "CompanionNetwork", path: ".",
                exclude: ["Tests", "README.md", "build.command", "build"],
                sources: ["CompanionConnection.swift", "CompanionNetzwerk.swift", "MerlinState.swift", "MerlinDiagnostics.swift", "WiringPlan.swift", "ChecklistPDF.swift", "PDFFormRegistry.swift", "MerlinView.swift"],
                swiftSettings: [.define("TESTING")]),
        .testTarget(name: "CompanionNetworkTests", dependencies: ["CompanionNetwork"], path: "Tests")
    ]
)
