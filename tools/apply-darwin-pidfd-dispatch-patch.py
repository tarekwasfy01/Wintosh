#!/usr/bin/env python3
"""Wire Darwin_Computa's existing pidfd implementation into x64 syscalls."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-pidfd-dispatch-patch.py <syscall64.cpp>")

path = Path(sys.argv[1])
raw = path.read_bytes()
eol = "\r\n" if b"\r\n" in raw else "\n"
source = raw.decode("utf-8").replace("\r\n", "\n")
marker = "WINTOSH_PIDFD_DISPATCH"
if marker not in source:
    anchor = "        case X64_SYS_timerfd_create:\n"
    if anchor not in source:
        raise SystemExit("pidfd dispatch anchor not found in syscall64.cpp")
    replacement = (
        "        case X64_SYS_pidfd_open: {\n"
        "            // WINTOSH_PIDFD_DISPATCH: KPidFd is implemented, but was not wired into x64 dispatch.\n"
        "            if (!cpu->thread || !cpu->thread->process) { ret = (U64)-K_ENOSYS; break; }\n"
        "            if ((a2 & ~0x800ULL) != 0) { ret = (U64)-K_EINVAL; break; }\n"
        "            ret = (U64)(S64)(S32)syscall_pidfd_open(cpu->thread, (U32)a1, (U32)a2);\n"
        "            break;\n"
        "        }\n"
        + anchor
    )
    source = source.replace(anchor, replacement, 1)
    path.write_bytes(source.replace("\n", eol).encode("utf-8"))
