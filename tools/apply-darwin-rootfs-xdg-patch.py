#!/usr/bin/env python3
"""Stage Darling's declared xdg-user-dirs helper in the Darwin rootfs ZIP."""

import sys


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-rootfs-xdg-patch.py <Darwin_Computa>/tools/rootfs-darling/build-darling-zip.sh")

path = sys.argv[1]
with open(path, encoding="utf-8") as source_file:
    source = source_file.read()

marker = "copy /usr/bin/xdg-user-dir"
if marker not in source:
    anchor = '''done

# --- overlay layer: the Darwin prefix (dyld, libSystem, frameworks) ---
'''
    patch = '''done

# WINTOSH_DARLING_STAGE_XDG_USER_DIR: darling-core declares this host helper as
# a runtime dependency and darlingserver invokes it during prefix setup.
if [ ! -f /usr/bin/xdg-user-dir ]; then
    echo "ERROR: xdg-user-dirs dependency missing from build image" >&2
    exit 2
fi
copy /usr/bin/xdg-user-dir

# --- overlay layer: the Darwin prefix (dyld, libSystem, frameworks) ---
'''
    if anchor not in source:
        raise SystemExit("Darling rootfs ZIP staging boundary not found; inspect source revision")
    source = source.replace(anchor, patch, 1)

with open(path, "w", encoding="utf-8", newline="") as output:
    output.write(source)
