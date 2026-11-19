#!/bin/sh
set -eu
cd "$(dirname "$0")"
if command -v msgfmt >/dev/null 2>&1; then
  mkdir -p locale/sv/LC_MESSAGES
  msgfmt po/sv.po -o locale/sv/LC_MESSAGES/gnomojo.mo
fi
exec python3 src/gnomojo.py "$@"
