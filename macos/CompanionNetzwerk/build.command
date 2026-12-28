#!/bin/bash
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
APP_NAME="Companion Netzwerk.app"
BUILD_DIR="$HERE/build"
APP="$BUILD_DIR/$APP_NAME"
DEST="$HOME/Applications/$APP_NAME"

if ! /usr/bin/xcrun --find swiftc >/dev/null 2>&1; then
    echo "Fehler: Apple Command Line Tools fehlen."
    echo "Installiere sie mit: xcode-select --install"
    exit 1
fi

mkdir -p "$BUILD_DIR"
rm -rf "$APP"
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
    <key>CFBundleShortVersionString</key><string>0.1.0</string>
    <key>CFBundleVersion</key><string>1</string>
    <key>LSMinimumSystemVersion</key><string>13.0</string>
    <key>NSHighResolutionCapable</key><true/>
    <key>NSLocalNetworkUsageDescription</key>
    <string>Prüft, ob der Companion-Server über das lokale Netzwerk für das iPad erreichbar ist.</string>
    <key>NSLocationWhenInUseUsageDescription</key>
    <string>Der WLAN-Name kann zur Orientierung am Veranstaltungsort angezeigt werden. Die App fragt keine Standortdaten ab.</string>
</dict>
</plist>
PLIST

echo "Erstelle native macOS-App ..."
/usr/bin/xcrun swiftc -O -parse-as-library \
    -framework SwiftUI \
    -framework AppKit \
    -framework CoreImage \
    -framework CoreWLAN \
    -o "$APP/Contents/MacOS/CompanionNetzwerk" \
    "$HERE/CompanionNetzwerk.swift"

/usr/bin/codesign --force --sign - "$APP"
mkdir -p "$HOME/Applications"
/usr/bin/ditto "$APP" "$DEST"

echo
echo "Fertig installiert: $DEST"
echo "Starte Companion Netzwerk ..."
/usr/bin/open "$DEST"
