#!/usr/bin/env bash
# Installs Momentum Screener for the current user. No sudo. Run again to update; your settings and data are kept.
set -euo pipefail
KITE=0.3.1
SHA_x86_64=f9a6768a4d709b63c203a0e0bde9aa2d1fdd54c77f15aa90c03afcb892d4e80c
SHA_aarch64=7891b8444b9a92a393c6239eb0e3bf5b8d09e61ee3f0932aaa8a898e3e275185
here=$(cd "$(dirname "$0")" && pwd); share=${XDG_DATA_HOME:-$HOME/.local/share}; dir=$share/momentum-screener
fail(){ echo "Install failed: $*" >&2; exit 1; }
[ "$(id -u)" != 0 ] || fail "run this as your normal user, without sudo."
command -v python3 >/dev/null || fail "Python 3.9 or newer is needed."
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || fail "Python 3.9 or newer is needed."
mkdir -p "$dir/app" "$dir/runtime" "$share/applications"
for f in app.py screener.py template.html about.html README.md; do cp "$here/app/$f" "$dir/app/"; done
[ -e "$dir/app/config.json" ] || cp "$here/app/config.json" "$dir/app/"
if ! command -v kite >/dev/null && [ ! -x "$dir/runtime/kite" ]; then
  arch=$(uname -m); [ "$arch" = arm64 ] && arch=aarch64
  case $arch in x86_64) sha=$SHA_x86_64;; aarch64) sha=$SHA_aarch64;; *) fail "unsupported processor: $arch";; esac
  command -v curl >/dev/null || fail "curl is needed."
  echo "Downloading Zerodha's Kite CLI $KITE..."; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
  curl -fsSL "https://github.com/zerodha/kite-cli/releases/download/v$KITE/kite-$KITE-$arch-unknown-linux-musl.tar.gz" -o "$tmp/kite.tar.gz" || fail "could not download the Kite CLI."
  echo "$sha  $tmp/kite.tar.gz" | sha256sum -c --quiet || fail "the Kite CLI download does not match its checksum."
  tar -xzf "$tmp/kite.tar.gz" -C "$tmp" kite; install -m 755 "$tmp/kite" "$dir/runtime/kite"
fi
cat > "$dir/start.sh" <<'X'
#!/usr/bin/env bash
cd "$(dirname "$(readlink -f "$0")")" || exit 1
python3 app/app.py "$@" && exit 0
echo; [ -t 0 ] && read -rp 'The screener stopped because of the problem shown above. Press Enter to close.'
exit 1
X
cat > "$dir/uninstall.sh" <<X
#!/usr/bin/env bash
rm -rf "$dir" "$share/applications/momentum-screener.desktop"
echo 'Momentum Screener removed. Your Kite login file, if any, was not touched.'
X
chmod +x "$dir/start.sh" "$dir/uninstall.sh"
cat > "$share/applications/momentum-screener.desktop" <<X
[Desktop Entry]
Type=Application
Name=Momentum Screener
Comment=Ranks NSE stocks by 12-1 month momentum. Login needs a KITE account.
Exec="$dir/start.sh"
Terminal=true
Categories=Office;Finance;
X
printf '\nInstalled. Open "Momentum Screener" from your app menu, or run:\n  "%s/start.sh"\nLogin needs a KITE account (Zerodha). The first start takes about 3 minutes.\nTo remove it: "%s/uninstall.sh"\n' "$dir" "$dir"
