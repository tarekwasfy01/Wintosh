#!/usr/bin/env python3
"""Expose Darling's copy-prefix mode to WSL1 launches through an opt-in host flag."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-copy-prefix-mode-patch.py <Darwin_Computa>/source/sdl/main.cpp")

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
if "WINTOSH_DARLING_COPY_PREFIX_MODE" in source:
    raise SystemExit(0)
anchor = '''    a.envValues.push_back(BString::copy("DPREFIX=/usr/libexec/darling"));'''
replacement = '''    // WSL1 has no real mount namespace/overlayfs. Allow the launcher to request
    // Darling's supported copy-prefix mode explicitly for this runtime session.
    if (std::getenv("WINTOSH_DARLING_COPY_PREFIX")) {
        a.envValues.push_back(BString::copy("DARLING_NOOVERLAYFS=1"));
    }
    a.envValues.push_back(BString::copy("DPREFIX=/usr/libexec/darling"));'''
if anchor not in source:
    raise SystemExit("Darling DPREFIX environment anchor not found")
path.write_text(source.replace(anchor, replacement, 1), encoding="utf-8", newline="")
print(f"DARWIN_COPY_PREFIX_MODE_PATCHED={path}")
