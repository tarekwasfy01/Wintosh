#!/usr/bin/env python3
"""Make Darwin_Computa forward WintOS's encoded init argv into Darling."""
import sys


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-argv-startup-patch.py <Darwin_Computa>/source/sdl/main.cpp")

path = sys.argv[1]
source = open(path, encoding="utf-8").read()
if '"DSERVER_INIT_ARGV="' in source and '"LD_PRELOAD=/usr/lib/wintosh/libdserver-init-argv.so"' in source:
    raise SystemExit(0)

anchor = '''    BString first = guestArgs[0];
    if (first.endsWith("darlingserver")) {'''
replacement = '''    // Forward WintOS's ASCII-safe encoded init arguments to the Darling mldr.
    if (const char* dsInitArgv = std::getenv("DSERVER_INIT_ARGV")) {
        if (dsInitArgv[0]) {
            a.envValues.push_back(BString::copy((std::string("DSERVER_INIT_ARGV=") + dsInitArgv).c_str()));
            a.envValues.push_back(BString::copy("LD_PRELOAD=/usr/lib/wintosh/libdserver-init-argv.so"));
        }
    }

    BString first = guestArgs[0];
    if (first.endsWith("darlingserver")) {'''

if anchor not in source:
    raise SystemExit("Darwin_Computa startup anchor not found; inspect upstream source version")
with open(path, "w", encoding="utf-8", newline="") as output:
    output.write(source.replace(anchor, replacement, 1))
