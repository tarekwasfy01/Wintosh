#!/usr/bin/env python3
"""Mount a WintOS ZIP before base ZIPs so first-entry-wins VFS honors overrides."""

import sys


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-extra-zip-patch.py <Darwin_Computa>/source/sdl/main.cpp")

path = sys.argv[1]
source = open(path, encoding="utf-8").read()

old_layer = '''    a.addZip(dist.stringByApppendingPath("glibc-rootfs64.zip"));
    a.addZip(dist.stringByApppendingPath("darling.zip"));
    // Optional final layer for WintOS probes and future app-specific overlays.
    // This is inherited from the WSL host and intentionally not persisted.
    if (const char* extraZip = std::getenv("WINTOSH_DARWIN_EXTRA_ZIP")) {
        if (extraZip[0]) {
            a.addZip(BString::copy(extraZip));
        }
    }'''
new_layer = '''    // FsZip keeps the first file for duplicate paths. Put this optional WintOS
    // layer first so a temporary replacement (for example darlingserver) wins.
    if (const char* extraZip = std::getenv("WINTOSH_DARWIN_EXTRA_ZIP")) {
        if (extraZip[0]) {
            a.addZip(BString::copy(extraZip));
        }
    }
    a.addZip(dist.stringByApppendingPath("glibc-rootfs64.zip"));
    a.addZip(dist.stringByApppendingPath("darling.zip"));'''

if old_layer in source:
    source = source.replace(old_layer, new_layer, 1)
elif 'std::getenv("WINTOSH_DARWIN_EXTRA_ZIP")' not in source:
    anchor = '''    a.addZip(dist.stringByApppendingPath("darling.zip"));

    a.envValues.push_back(BString::copy("HOME=/home/username"));'''
    replacement = new_layer + '''

    a.envValues.push_back(BString::copy("HOME=/home/username"));'''
    if anchor not in source:
        raise SystemExit("Darwin_Computa rootfs ZIP anchor not found; inspect source version")
    source = source.replace(anchor, replacement, 1)
else:
    start = source.find('    if (const char* extraZip = std::getenv("WINTOSH_DARWIN_EXTRA_ZIP")) {')
    first_zip = source.find('    a.addZip(dist.stringByApppendingPath("glibc-rootfs64.zip"));', start)
    if start < 0 or first_zip < 0 or start > first_zip:
        raise SystemExit("WintOS ZIP is not mounted before the base archives")
    raise SystemExit(0)

with open(path, "w", encoding="utf-8", newline="") as output:
    output.write(source)
