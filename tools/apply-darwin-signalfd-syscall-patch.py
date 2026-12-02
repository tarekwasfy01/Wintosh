#!/usr/bin/env python3
"""Route x86-64 signalfd syscalls and sync through Darwin_Computa."""
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-signalfd-syscall-patch.py <syscall64.cpp>")

path = sys.argv[1]
with open(path, encoding="utf-8") as f:
    source = f.read()

def insert_once(anchor: str, replacement: str, description: str) -> None:
    global source
    if replacement.strip() in source:
        return
    if anchor not in source:
        raise SystemExit(f"{description} anchor not found")
    source = source.replace(anchor, replacement, 1)

insert_once(
    '#include "kpidfd.h"  // syscall_pidfd_open (darlingserver process monitor)\n',
    '#include "kpidfd.h"  // syscall_pidfd_open (darlingserver process monitor)\n'
    '#include "ksignal.h" // KSignal-backed Linux signalfd descriptors\n',
    "syscall64 include",
)
insert_once(
    "#define X64_SYS_eventfd2          290\n",
    "#define X64_SYS_sync              162\n"
    "#define X64_SYS_signalfd          282\n"
    "#define X64_SYS_signalfd4         289\n"
    "#define X64_SYS_eventfd2          290\n",
    "syscall number",
)
insert_once(
    '        case 290: return "eventfd2";\n',
    '        case 162: return "sync";\n'
    '        case 282: return "signalfd";\n'
    '        case 289: return "signalfd4";\n'
    '        case 290: return "eventfd2";\n',
    "syscall name",
)

marker = "// WINTOSH_X64_SIGNALFD_SYSCALL"
if marker not in source:
    anchor = "        case X64_SYS_eventfd:\n"
    replacement = """        case X64_SYS_sync:
            // WINTOSH_X64_SIGNALFD_SYSCALL: Darwin_Computa uses a private virtual
            // rootfs; sync(2) has no host filesystem state to flush in this backend.
            ret = 0;
            break;
        case X64_SYS_signalfd:
        case X64_SYS_signalfd4: {
            // Reuse Boxedwine's KSignal implementation, but bounce the 64-bit guest
            // mask pointer instead of truncating it to its 32-bit kernel address.
            if (!cpu->thread || !cpu->thread->process) { ret = (U64)-K_ENOSYS; break; }
            U32 flags = (nr == X64_SYS_signalfd4) ? (U32)a4 : 0;
            const U32 allowedFlags = 0x80000u | 0x800u; // SFD_CLOEXEC | SFD_NONBLOCK
            if ((flags & ~allowedFlags) || a3 != 8 || (S32)a1 < -1) {
                ret = (U64)-K_EINVAL;
                break;
            }
            U32 mask32 = bounceSockaddrTo32(cpu, a2, 8, nullptr);
            if (!mask32) { ret = (U64)-K_EFAULT; break; }
            U32 result = syscall_signalfd4(cpu->thread, (S32)a1, mask32, 8, flags);
            ret = (U64)(S64)(S32)result;
            break;
        }
""" + anchor
    if anchor not in source:
        raise SystemExit("eventfd syscall dispatch anchor not found")
    source = source.replace(anchor, replacement, 1)

with open(path, "w", encoding="utf-8", newline="") as f:
    f.write(source)
