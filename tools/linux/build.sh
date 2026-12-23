#!/usr/bin/env bash
# Build from the same tree used on Windows; optional CMAKE_PREFIX_PATH helps
# isolated SDKs. No packages, permissions, or personal saves are changed here.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
build="${TE4_BUILD_DIR:-$ROOT/.linux/build}"
cmake -S "$ROOT/overhaul" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE="${TE4_BUILD_TYPE:-RelWithDebInfo}" "$@"
cmake --build "$build" --parallel "${TE4_JOBS:-4}"
