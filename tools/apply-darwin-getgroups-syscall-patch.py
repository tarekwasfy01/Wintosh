#!/usr/bin/env python3
"""Implement Linux x86-64 getgroups for DarlingServer in Darwin mode."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-getgroups-syscall-patch.py <Darwin_Computa>/source/kernel/syscall64.cpp")

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")

macro_anchor = "#define X64_SYS_getgid            104\n"
macro = "#define X64_SYS_getgroups         115\n"
if macro not in source:
    if macro_anchor not in source:
        raise SystemExit("getgid syscall constant anchor not found")
    source = source.replace(macro_anchor, macro_anchor + macro, 1)

setgroups_macro = "#define X64_SYS_setgroups         116\n"
if setgroups_macro not in source:
    source = source.replace(macro, macro + setgroups_macro, 1)

name_anchor = '        case 111: return "getpgrp";\n'
name_case = '        case 115: return "getgroups";\n'
if name_case not in source:
    if name_anchor not in source:
        raise SystemExit("x64 syscall name table anchor not found")
    source = source.replace(name_anchor, name_anchor + name_case, 1)

setgroups_name = '        case 116: return "setgroups";\n'
if setgroups_name not in source:
    source = source.replace(name_case, name_case + setgroups_name, 1)

dispatch_anchor = "        case X64_SYS_getuid:\n"
dispatch = '''        case X64_SYS_getgroups: {
            // DarlingServer queries the Linux host's supplementary groups before
            // dropping privileges. Model Boxedwine's single-group process model
            // consistently with the existing 32-bit getgroups implementation.
            const S64 size = static_cast<S64>(a1);
            if (size < 0) { ret = (U64)-K_EINVAL; break; }
            if (!cpu->thread || !cpu->thread->process) { ret = (U64)-K_ENOSYS; break; }
            if (size > 0) {
                if (!a2) { ret = (U64)-K_EFAULT; break; }
                cpu->memory->writed(a2, cpu->thread->process->groupId);
            }
            ret = 1;
            break;
        }
'''
setgroups_dispatch = '''        case X64_SYS_setgroups: {
            // Mirror the existing 32-bit setgroups model: the process tracks a
            // single group ID, which DarlingServer uses while dropping ids.
            const S64 size = static_cast<S64>(a1);
            if (size < 0) { ret = (U64)-K_EINVAL; break; }
            if (!cpu->thread || !cpu->thread->process) { ret = (U64)-K_ENOSYS; break; }
            if (size > 0) {
                if (!a2) { ret = (U64)-K_EFAULT; break; }
                cpu->thread->process->groupId = cpu->memory->readd(a2);
            }
            ret = 0;
            break;
        }
'''
if "case X64_SYS_getgroups:" not in source:
    if dispatch_anchor not in source:
        raise SystemExit("x64 getuid dispatch anchor not found")
    source = source.replace(dispatch_anchor, dispatch + dispatch_anchor, 1)
if "case X64_SYS_setgroups:" not in source:
    if "case X64_SYS_getgroups:" not in source:
        raise SystemExit("getgroups dispatch insertion did not complete")
    source = source.replace(dispatch, dispatch + setgroups_dispatch, 1)

path.write_text(source, encoding="utf-8", newline="")
print(f"DARWIN_GETGROUPS_SYSCALL_PATCHED={path}")
