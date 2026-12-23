#!/usr/bin/env bash
# Usage: run.sh OLD_V12_DIR NEW_V13_DIR [RESULT_CSV]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
old="$(cd "$1" && pwd)"
new="$(cd "$2" && pwd)"
out="${3:-$here/results-rerun.csv}"
case "$out" in /*) ;; *) out="$PWD/$out" ;; esac
: >"$out"
cd "$new"
while IFS= read -r f; do
    "$here/beam-check" "$old/$f" "$new/$f" >>"$out"
done <"$here/beam-files.txt"
echo "Verified $(wc -l <"$out") paired cases: $out"
