#!/usr/bin/env python3
"""Pass the WintOS merged-prefix contract into DarlingServer."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-inplace-mode-patch.py <Darwin_Computa>/source/sdl/main.cpp")

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
if "WINTOSH_DARLING_INPLACE=1" in source:
    raise SystemExit(0)
old = '''    // WSL1 has no real mount namespace/overlayfs. Allow the launcher to request
    // Darling's supported copy-prefix mode explicitly for this runtime session.
    if (std::getenv("WINTOSH_DARLING_COPY_PREFIX")) {
        a.envValues.push_back(BString::copy("DARLING_NOOVERLAYFS=1"));
    }
    a.envValues.push_back(BString::copy("DPREFIX=/usr/libexec/darling"));'''
new = '''    // This Darwin_Computa backend has a single merged rootfs and no real mount
    // namespace. DarlingServer must reuse that prefix in place instead of
    // copying or attempting an overlay mount.
    a.envValues.push_back(BString::copy("WINTOSH_DARLING_INPLACE=1"));
    a.envValues.push_back(BString::copy("DPREFIX=/usr/libexec/darling"));'''
if old not in source:
    raise SystemExit("Darling copy-prefix environment anchor not found")
path.write_text(source.replace(old, new, 1), encoding="utf-8", newline="")
print(f"DARWIN_INPLACE_MODE_PATCHED={path}")
