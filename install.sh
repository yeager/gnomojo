#!/bin/sh
set -eu
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
DEST="${XDG_DATA_HOME:-$HOME/.local/share}"
mkdir -p "$DEST/gnomojo/src" "$DEST/gnomojo/assets" "$DEST/applications" "$DEST/icons/hicolor/scalable/apps" "$DEST/locale"
cp "$ROOT/src/gnomojo.py" "$DEST/gnomojo/src/gnomojo.py"
cp "$ROOT/run.sh" "$DEST/gnomojo/run.sh"
mkdir -p "$DEST/gnomojo/po"
cp "$ROOT/po/sv.po" "$DEST/gnomojo/po/sv.po"
cp -R "$ROOT/assets/." "$DEST/gnomojo/assets/"
chmod +x "$DEST/gnomojo/run.sh"
cat > "$DEST/gnomojo/gnomojo" <<EOF
#!/bin/sh
exec "$DEST/gnomojo/run.sh" "\$@"
EOF
chmod +x "$DEST/gnomojo/gnomojo"
sed "s|^Exec=gnomojo$|Exec=$DEST/gnomojo/gnomojo|" "$ROOT/com.github.yeager.GnoMojo.desktop" > "$DEST/applications/com.github.yeager.GnoMojo.desktop"
cp "$ROOT/data/com.github.yeager.GnoMojo.svg" "$DEST/icons/hicolor/scalable/apps/com.github.yeager.GnoMojo.svg"
if command -v msgfmt >/dev/null 2>&1; then
  mkdir -p "$DEST/locale/sv/LC_MESSAGES"
  msgfmt "$ROOT/po/sv.po" -o "$DEST/locale/sv/LC_MESSAGES/gnomojo.mo"
fi
echo "Installed GnoMojo for the current user."
