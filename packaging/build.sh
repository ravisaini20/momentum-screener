#!/usr/bin/env bash
# Builds both downloads into dist/. No market data or login details are included.
set -euo pipefail
PY=3.14.4;  PY_SHA=cda80a9b1e75c0f1b4f9872ca1b417f0d19bce32facc811aea9180e70fad5fb9
KITE=0.3.1; KITE_SHA=f2a949dffcdf950d1075a45c5773576853c245105d0f2a24d7dd9395ccdebe9a
here=$(cd "$(dirname "$0")" && pwd); src=$(dirname "$here"); out=$src/dist; files=(app.py screener.py config.json template.html about.html README.md)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; rm -rf "$out"; mkdir -p "$out"
curl -fsSL "https://www.python.org/ftp/python/$PY/python-$PY-embed-amd64.zip" -o "$tmp/py.zip"
curl -fsSL "https://github.com/zerodha/kite-cli/releases/download/v$KITE/kite-$KITE-x86_64-pc-windows-msvc.zip" -o "$tmp/kite.zip"
printf '%s  %s\n' "$PY_SHA" "$tmp/py.zip" "$KITE_SHA" "$tmp/kite.zip" | sha256sum -c --quiet
w=$tmp/win/MomentumScreener; mkdir -p "$w/app" "$w/runtime"; (cd "$src" && cp "${files[@]}" "$w/app/")
unzip -q "$tmp/py.zip" -d "$w/runtime"; mv "$w/runtime/LICENSE.txt" "$w/runtime/PYTHON-LICENSE.txt"
unzip -q "$tmp/kite.zip" kite.exe LICENSE -d "$w/runtime"; mv "$w/runtime/LICENSE" "$w/runtime/KITE-CLI-LICENSE.txt"
printf '\r\n..\\app\r\n' >> "$(ls "$w"/runtime/python*._pth)"
cp "$here/windows/START.bat" "$here/windows/README-FIRST.txt" "$w/"; (cd "$tmp/win" && zip -qr -9 "$out/MomentumScreener-Windows.zip" MomentumScreener)
l=$tmp/lin/MomentumScreener; mkdir -p "$l/app"; (cd "$src" && cp "${files[@]}" "$l/app/"); install -m 755 "$here/linux/install.sh" "$l/"
tar -czf "$out/MomentumScreener-Linux.tar.gz" --owner=0 --group=0 --numeric-owner -C "$tmp/lin" MomentumScreener
cd "$out" && sha256sum MomentumScreener-* > SHA256SUMS.txt && ls -lh
