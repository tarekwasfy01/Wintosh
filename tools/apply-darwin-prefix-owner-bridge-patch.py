#!/usr/bin/env python3
"""Forward the real WSL owner UID for Darling's emulated root prefix check."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-prefix-owner-bridge-patch.py <Darwin_Computa>/source/sdl/main.cpp")

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
marker = "WINTOSH_DARLING_PREFIX_OWNER_UID"
if marker in source:
    raise SystemExit(0)

anchor = '''    a.envValues.push_back(BString::copy("DPREFIX=/usr/libexec/darling"));'''
replacement = '''    // A Boxedwine process reports guest UID 0 while the WSL host owns the
    // extracted rootfs as its ordinary UID. Forward that host UID only when
    // explicitly requested; DarlingServer still checks that the prefix is not
    // group- or world-writable.
    if (std::getenv("WINTOSH_DARLING_PREFIX_OWNER")) {
        a.envValues.push_back(BString::copy((std::string("WINTOSH_DARLING_PREFIX_OWNER_UID=") + std::to_string(::getuid())).c_str()));
    }
    a.envValues.push_back(BString::copy("DPREFIX=/usr/libexec/darling"));'''
if anchor not in source:
    raise SystemExit("Darling prefix environment anchor not found")

if "#include <unistd.h>" not in source:
    include_anchor = '#include "knativesystem.h"\n'
    if include_anchor not in source:
        raise SystemExit("native system include anchor not found")
    source = source.replace(include_anchor, include_anchor + "\n#ifndef BOXEDWINE_MSVC\n#include <unistd.h>\n#endif\n", 1)
source = source.replace(anchor, replacement, 1)
path.write_text(source, encoding="utf-8", newline="")
print(f"DARWIN_PREFIX_OWNER_BRIDGE_PATCHED={path}")
