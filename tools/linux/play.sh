#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
case "${1:-legacy}" in
  legacy) binary=t-engine; profile=play-poe2-v2 ;;
  jit21) binary=t-engine-luajit21; profile=play-luajit21-experimental ;;
  *) echo "Usage: $0 [legacy|jit21]" >&2; exit 2 ;;
esac
exe="$ROOT/overhaul/bin/Debug/$binary"
[[ -x "$exe" ]] || { echo "Build $binary first." >&2; exit 1; }
# Never share profiles or older Windows saves across VM versions.
home="$ROOT/.linux/$profile/home"
settings="$home/.t-engine/4.0/settings"
mkdir -p "$settings"
[[ -e "$settings/disable_all_connectivity.cfg" ]] || printf 'disable_all_connectivity = true\n' > "$settings/disable_all_connectivity.cfg"
[[ -e "$settings/resolution.cfg" ]] || printf "window.size = '1280x800 Windowed'\n" > "$settings/resolution.cfg"
cd "$ROOT/.linux/$profile"
exec "$exe" --home "$home" --no-steam --no-web --flush-stdout
