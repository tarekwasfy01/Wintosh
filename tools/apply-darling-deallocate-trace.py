#!/usr/bin/env python3
"""Instrument an isolated DarlingServer tree around the XNU deallocate trap."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-deallocate-trace.py <DarlingServer-source>")

root = Path(sys.argv[1])
trap = root / "duct-tape/xnu/osfmk/ipc/mach_kernelrpc.c"
trap_source = trap.read_text(encoding="utf-8")
write_decl = "extern long write(int, const void*, unsigned long);\n"
if write_decl not in trap_source:
    include_anchor = "#include <kdp/kdp_dyld.h>\n"
    if include_anchor not in trap_source:
        raise SystemExit("mach_kernelrpc.c declaration anchor not found")
    trap_source = trap_source.replace(include_anchor, include_anchor + write_decl, 1)
if "WINTOSH_DEALLOC_XNU_ENTER" not in trap_source:
    anchor = "\trv = mach_port_deallocate(task->itk_space, args->name);"
    if anchor not in trap_source:
        raise SystemExit("XNU mach_port_deallocate call anchor not found")
    replacement = (
        '\t(void)write(2, "WINTOSH_DEALLOC_XNU_ENTER\\n", sizeof("WINTOSH_DEALLOC_XNU_ENTER\\n") - 1);\n'
        + anchor
        + '\n\t(void)write(2, "WINTOSH_DEALLOC_XNU_RETURN\\n", sizeof("WINTOSH_DEALLOC_XNU_RETURN\\n") - 1);'
    )
    trap_source = trap_source.replace(anchor, replacement, 1)
    trap_source = trap_source.replace('#include <stdio.h>\n', '', 1)
    trap.write_text(trap_source, encoding="utf-8", newline="")
elif 'fprintf(stderr, "WINTOSH_DEALLOC_XNU_ENTER' in trap_source:
    trap_source = trap_source.replace('#include <stdio.h>\n', '', 1)
    trap_source = trap_source.replace(
        '\tfprintf(stderr, "WINTOSH_DEALLOC_XNU_ENTER target=%u name=%u\\n", args->target, args->name);\n\tfflush(stderr);',
        '\t(void)write(2, "WINTOSH_DEALLOC_XNU_ENTER\\n", sizeof("WINTOSH_DEALLOC_XNU_ENTER\\n") - 1);',
        1,
    )
    trap_source = trap_source.replace(
        '\tfprintf(stderr, "WINTOSH_DEALLOC_XNU_RETURN result=%d\\n", rv);\n\tfflush(stderr);',
        '\t(void)write(2, "WINTOSH_DEALLOC_XNU_RETURN\\n", sizeof("WINTOSH_DEALLOC_XNU_RETURN\\n") - 1);',
        1,
    )
    trap.write_text(trap_source, encoding="utf-8", newline="")

thread = root / "src/thread.cpp"
thread_source = thread.read_text(encoding="utf-8")
if "WINTOSH_DEALLOC_REPLY_ENTER" not in thread_source:
    anchor = "\t\t} else {\n\t\t\tcall->sendBasicReply(resultCode);\n\t\t}\n"
    if anchor not in thread_source:
        raise SystemExit("Thread::syscallReturn basic reply anchor not found")
    replacement = (
        "\t\t} else {\n"
        "\t\t\tif (call->number() == Call::Number::MachPortDeallocate) {\n"
        '\t\t\t\tfprintf(stderr, "WINTOSH_DEALLOC_REPLY_ENTER code=%d\\n", resultCode);\n'
        "\t\t\t\tfflush(stderr);\n"
        "\t\t\t}\n"
        "\t\t\tcall->sendBasicReply(resultCode);\n"
        "\t\t\tif (call->number() == Call::Number::MachPortDeallocate) {\n"
        '\t\t\t\tfprintf(stderr, "WINTOSH_DEALLOC_REPLY_RETURN\\n");\n'
        "\t\t\t\tfflush(stderr);\n"
        "\t\t\t}\n"
        "\t\t}\n"
    )
    thread_source = thread_source.replace(anchor, replacement, 1)
    thread.write_text(thread_source, encoding="utf-8", newline="")

print(f"DARLING_DEALLOC_TRACE_PATCHED={root}")
