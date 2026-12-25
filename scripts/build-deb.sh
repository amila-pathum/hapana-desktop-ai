#!/usr/bin/env bash
# Build an architecture-independent Debian installer from tracked sources.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
control="$root/packaging/debian/control"
version="$(awk '$1 == "Version:" {print $2}' "$control")"
[[ -n "$version" ]] || { echo "Missing package version" >&2; exit 1; }
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
install -d "$stage/DEBIAN" "$stage/usr/lib/hapana" "$stage/usr/bin" \
  "$stage/usr/share/applications" "$stage/usr/share/icons/hicolor/256x256/apps" \
  "$stage/usr/share/doc/hapana" "$root/dist"
install -m 644 "$control" "$stage/DEBIAN/control"
install -m 644 "$root"/src/hapana/*.py "$stage/usr/lib/hapana/"
cat > "$stage/usr/bin/hapana" <<'LAUNCHER'
#!/bin/sh
exec /usr/bin/python3 /usr/lib/hapana/hapana.py "$@"
LAUNCHER
chmod 755 "$stage/usr/bin/hapana"
install -m 644 "$root/packaging/debian/hapana.desktop" "$stage/usr/share/applications/"
install -m 644 "$root/packaging/debian/hapana.png" "$stage/usr/share/icons/hicolor/256x256/apps/"
install -m 644 "$root/packaging/debian/README" "$stage/usr/share/doc/hapana/README"
output="$root/dist/Hapana_Desktop_Pet_${version}_all.deb"
dpkg-deb --root-owner-group --build "$stage" "$output"
dpkg-deb --field "$output" Package Version Architecture Depends
printf '\nBuilt: %s\n' "$output"
