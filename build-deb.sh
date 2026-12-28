#!/bin/sh
set -eu
cd "$(dirname "$0")"
stage=$(mktemp -d)
chmod 755 "$stage"
trap 'rm -rf "$stage"' EXIT
install -d "$stage/DEBIAN" "$stage/usr/bin" "$stage/usr/lib/mv-medienregie/mv" "$stage/usr/share/applications" "$stage/usr/share/doc/mv-medienregie"
install -m 644 packaging/control "$stage/DEBIAN/control"
install -m 755 packaging/mv-medienregie "$stage/usr/bin/mv-medienregie"
install -m 644 packaging/mv-medienregie.desktop "$stage/usr/share/applications/"
install -m 644 mv/*.py "$stage/usr/lib/mv-medienregie/mv/"
install -m 644 README.md "$stage/usr/share/doc/mv-medienregie/"
dpkg-deb --root-owner-group --build "$stage" "${1:-mv-medienregie_0.1.5.1_all.deb}"
