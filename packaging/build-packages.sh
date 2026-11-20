#!/bin/sh
set -eu
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
VERSION="${1:-1.0.11}"
OUT="$ROOT/dist"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT HUP INT TERM
STAGE="$WORK/stage"

mkdir -p "$STAGE/usr/lib/gnomojo" "$STAGE/usr/lib/gnomojo/src" \
  "$STAGE/usr/lib/gnomojo/assets" "$STAGE/usr/lib/gnomojo/locale/sv/LC_MESSAGES" \
  "$STAGE/usr/bin" "$STAGE/usr/share/applications" \
  "$STAGE/usr/share/icons/hicolor/scalable/apps" "$STAGE/usr/share/doc/gnomojo"
cp "$ROOT/src/gnomojo.py" "$STAGE/usr/lib/gnomojo/src/"
cp -R "$ROOT/assets/." "$STAGE/usr/lib/gnomojo/assets/"
msgfmt "$ROOT/po/sv.po" -o "$STAGE/usr/lib/gnomojo/locale/sv/LC_MESSAGES/gnomojo.mo"
cp "$ROOT/README.md" "$STAGE/usr/share/doc/gnomojo/README.md"
cp "$ROOT/LICENSE" "$STAGE/usr/share/doc/gnomojo/LICENSE"
cp "$ROOT/data/com.github.yeager.GnoMojo.svg" \
  "$STAGE/usr/share/icons/hicolor/scalable/apps/com.github.yeager.GnoMojo.svg"
sed 's|^Exec=gnomojo$|Exec=/usr/bin/gnomojo|' \
  "$ROOT/com.github.yeager.GnoMojo.desktop" \
  > "$STAGE/usr/share/applications/com.github.yeager.GnoMojo.desktop"
cat > "$STAGE/usr/bin/gnomojo" <<'EOF'
#!/bin/sh
exec /usr/bin/python3 /usr/lib/gnomojo/src/gnomojo.py "$@"
EOF
chmod 0755 "$STAGE/usr/bin/gnomojo"

mkdir -p "$OUT/deb" "$OUT/rpm"
DEB="$WORK/deb"
mkdir -p "$DEB/DEBIAN"
cp -a "$STAGE/." "$DEB/"
sed "s/^Version: .*/Version: $VERSION/" "$ROOT/packaging/debian/control" > "$DEB/DEBIAN/control"
dpkg-deb --root-owner-group --build "$DEB" "$OUT/deb/gnomojo_${VERSION}_all.deb"

RPMTOP="$WORK/rpmbuild"
mkdir -p "$RPMTOP/BUILD" "$RPMTOP/BUILDROOT" "$RPMTOP/RPMS" "$RPMTOP/rpmdb" \
  "$RPMTOP/SOURCES" "$RPMTOP/SPECS" "$RPMTOP/SRPMS" "$WORK/gnomojo"
cp -a "$STAGE/." "$WORK/gnomojo/"
tar -czf "$RPMTOP/SOURCES/gnomojo-${VERSION}.tar.gz" -C "$WORK" gnomojo
sed "s/^Version:        .*/Version:        $VERSION/" \
  "$ROOT/packaging/rpm/gnomojo.spec" > "$RPMTOP/SPECS/gnomojo.spec"
rpmbuild -bb --define "_topdir $RPMTOP" --define "_dbpath $RPMTOP/rpmdb" \
  "$RPMTOP/SPECS/gnomojo.spec"
cp "$RPMTOP/RPMS/noarch/gnomojo-${VERSION}-1.noarch.rpm" "$OUT/rpm/"
printf 'Built packages:\n  %s\n  %s\n' \
  "$OUT/deb/gnomojo_${VERSION}_all.deb" \
  "$OUT/rpm/gnomojo-${VERSION}-1.noarch.rpm"
