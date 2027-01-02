#!/bin/bash
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
APP_NAME="Companion Netzwerk.app"
BUILD_DIR="${COMPANION_BUILD_DIR:-$HERE/build}"
STAGING_DIR="$(mktemp -d "${TMPDIR:-/tmp}/companion-build.XXXXXX")"
trap 'rm -rf "$STAGING_DIR"' EXIT
APP="$STAGING_DIR/$APP_NAME"
RESULT="$BUILD_DIR/$APP_NAME"
DEST="$HOME/Applications/$APP_NAME"
# Compile/sign without installing or launching for CI and review.
BUILD_ONLY="${1:-}"
if [[ -n "$BUILD_ONLY" && "$BUILD_ONLY" != "--build-only" ]]; then
    echo "Verwendung: bash build.command [--build-only]"
    exit 2
fi

if ! /usr/bin/xcrun --find swiftc >/dev/null 2>&1; then
    echo "Fehler: Apple Command Line Tools fehlen."
    echo "Installiere sie mit: xcode-select --install"
    exit 1
fi

mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key><string>de</string>
    <key>CFBundleExecutable</key><string>CompanionNetzwerk</string>
    <key>CFBundleIdentifier</key><string>de.kanujugend.companion-netzwerk</string>
    <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
    <key>CFBundleName</key><string>Companion Netzwerk</string>
    <key>CFBundleDisplayName</key><string>Companion Netzwerk</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleShortVersionString</key><string>0.3.3</string>
    <key>CFBundleVersion</key><string>6</string>
    <key>LSMinimumSystemVersion</key><string>13.0</string>
    <key>NSHighResolutionCapable</key><true/>
    <key>NSAppTransportSecurity</key>
    <dict><key>NSAllowsLocalNetworking</key><true/></dict>
    <key>NSLocalNetworkUsageDescription</key>
    <string>Prüft, ob der Companion-Server über das lokale Netzwerk für das iPad erreichbar ist.</string>
    <key>NSBluetoothAlwaysUsageDescription</key>
    <string>Liest den Verbindungsstatus des konfigurierten Saallautsprechers für den MV-Startcheck.</string>
    <key>NSLocationWhenInUseUsageDescription</key>
    <string>Der WLAN-Name kann zur Orientierung am Veranstaltungsort angezeigt werden. Die App fragt keine Standortdaten ab.</string>
</dict>
</plist>
PLIST

echo "Erstelle native macOS-App ..."
/usr/bin/xcrun swiftc -O -parse-as-library -target "$(uname -m)-apple-macosx13.0" \
    -framework SwiftUI \
    -framework AppKit \
    -framework CoreImage \
    -framework CoreWLAN \
    -framework CoreAudio \
    -framework IOBluetooth \
    -framework PDFKit \
    -o "$APP/Contents/MacOS/CompanionNetzwerk" \
    "$HERE/CompanionNetzwerk.swift" \
    "$HERE/CompanionConnection.swift" \
    "$HERE/MerlinState.swift" \
    "$HERE/MerlinDiagnostics.swift" \
    "$HERE/WiringPlan.swift" \
    "$HERE/ChecklistPDF.swift" \
    "$HERE/PDFFormRegistry.swift" \
    "$HERE/MerlinView.swift"

# Sign outside synced folders, which may attach Finder metadata during a build.
/usr/bin/codesign --force --sign - "$APP"
mkdir -p "$BUILD_DIR"
rm -rf "$RESULT"
/usr/bin/ditto "$APP" "$RESULT"
if [[ "$BUILD_ONLY" == "--build-only" ]]; then
    echo "Build erstellt: $RESULT"
    exit 0
fi
mkdir -p "$HOME/Applications"
/usr/bin/ditto "$APP" "$DEST"

echo
echo "Fertig installiert: $DEST"
echo "Starte Companion Netzwerk ..."
/usr/bin/open "$DEST"
