#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 2 ]]; then
    echo "usage: $0 <preload-source> <darling-rootfs-overlay-root>" >&2
    exit 64
fi
SOURCE=$1
OVERLAY_ROOT=$2
OUT="$OVERLAY_ROOT/usr/lib/wintosh/libdserver-init-argv.so"
mkdir -p "$(dirname "$OUT")"
g++ -std=c++17 -O2 -Wall -Wextra -Werror -fPIC -shared "$SOURCE" -o "$OUT"
chmod 0755 "$OUT"
printf 'DARLING_INIT_ARGV_SHIM=%s\n' "$OUT"
