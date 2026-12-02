#!/usr/bin/env python3
"""Treat umount2 as a no-op in Darwin_Computa's virtualized rootfs view."""

import sys


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-umount2-patch.py <Darwin_Computa>/source/kernel/syscall64.cpp")

path = sys.argv[1]
with open(path, encoding="utf-8") as source_file:
    source = source_file.read()

define_marker = "#define X64_SYS_umount2"
if define_marker not in source:
    define_anchor = "#define X64_SYS_mount             165\n"
    if define_anchor not in source:
        raise SystemExit("Darwin_Computa mount syscall define not found; inspect source revision")
    source = source.replace(define_anchor, define_anchor + "#define X64_SYS_umount2           166\n", 1)

case_marker = "// WINTOSH_DARWIN_UMOUNT2_NOOP"
if case_marker not in source:
    case_anchor = '''        case X64_SYS_mount:
            // mount(source, target, fstype, flags, data). Same rationale as
            // unshare: the guest VFS already presents the rootfs/zip layout, so
            // the launcher's overlayfs/bind mounts are unnecessary. Accept as a
            // no-op so prefix setup proceeds. (If a real bind is ever needed,
            // this is where to map it onto the VFS.)
            ret = 0;
            break;
'''
    case_patch = case_anchor + '''        case X64_SYS_umount2:
            // WINTOSH_DARWIN_UMOUNT2_NOOP: mount/unshare are no-ops because
            // Darwin_Computa's rootfs is already a private virtual view. There
            // is no host mount to detach; keep Darling's paired teardown call
            // successful as well.
            ret = 0;
            break;
'''
    if case_anchor not in source:
        raise SystemExit("Darwin_Computa mount syscall handler not found; inspect source revision")
    source = source.replace(case_anchor, case_patch, 1)

with open(path, "w", encoding="utf-8", newline="") as output:
    output.write(source)
