#!/usr/bin/env python3
"""Route Linux x86-64 fork(2) to Darwin_Computa's existing process copier."""

import sys


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-fork-syscall-patch.py <Darwin_Computa>/source/kernel/syscall64.cpp")

path = sys.argv[1]
with open(path, encoding="utf-8") as source_file:
    source = source_file.read()

clone_anchor = """        case X64_SYS_clone:
"""
if "// WINTOSH_DARWIN_FORK_SYSCALL" not in source:
    fork_patch = """        case X64_SYS_fork:
            // WINTOSH_DARWIN_FORK_SYSCALL: Linux x86-64 fork() has no arguments.
            // SIGCHLD (17) is the clone exit signal; forkProcess64 already makes
            // a private memory snapshot and gives the child a zero return value.
            if (cpu->thread && cpu->thread->process && cpu->thread->process->memory64) {
                ret = cpu->thread->process->forkProcess64(cpu->thread, 17, 0, 0);
            } else {
                ret = (U64)-K_ENOSYS;
            }
            break;
"""
    if clone_anchor not in source:
        raise SystemExit("Darwin_Computa clone syscall handler not found; inspect source revision")
    source = source.replace(clone_anchor, fork_patch + clone_anchor, 1)

if "// WINTOSH_DARWIN_VFORK_SYSCALL" not in source:
    vfork_patch = """        case X64_SYS_vfork:
            // WINTOSH_DARWIN_VFORK_SYSCALL: Boxedwine has no suspended-parent
            // scheduler primitive yet. Use the same private snapshot as fork so
            // vfork-based shells can exec helpers; the parent can still wait4.
            if (cpu->thread && cpu->thread->process && cpu->thread->process->memory64) {
                ret = cpu->thread->process->forkProcess64(cpu->thread, 17, 0, 0);
            } else {
                ret = (U64)-K_ENOSYS;
            }
            break;
"""
    if clone_anchor not in source:
        raise SystemExit("Darwin_Computa clone syscall handler not found; inspect source revision")
    source = source.replace(clone_anchor, vfork_patch + clone_anchor, 1)

with open(path, "w", encoding="utf-8", newline="") as output:
    output.write(source)
