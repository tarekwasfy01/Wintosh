#!/usr/bin/env python3
"""Add temporary entry/return markers to an isolated Darling libkqueue tree."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-kqueue-entry-trace.py <Darling-source>")

root = Path(sys.argv[1]) / "src" / "external" / "libkqueue" / "src"
kqueue = root / "common" / "kqueue.c"
machport = root / "linux" / "machport.c"

source = kqueue.read_text(encoding="utf-8")
if "WINTOSH_KQUEUE_IMPL_ENTER" not in source:
    include = '#include <sys/types.h>\n'
    if include not in source:
        raise SystemExit("libkqueue kqueue.c sys/types include anchor not found")
    source = source.replace(include, include + "#include <unistd.h>\n", 1)
    anchor = "kqueue_impl(void)\n{\n"
    if anchor not in source:
        raise SystemExit("kqueue_impl entry anchor not found")
    source = source.replace(
        anchor,
        anchor + '    (void)write(2, "WINTOSH_KQUEUE_IMPL_ENTER\\n", 26);\n',
        1,
    )
    kqueue.write_text(source, encoding="utf-8", newline="")

source = machport.read_text(encoding="utf-8")
if "WINTOSH_KQCHAN_RPC_ENTER" not in source:
    anchor = "\tint status = _dserver_rpc_kqchan_mach_port_open_4libkqueue("
    if anchor not in source:
        raise SystemExit("kqchan RPC call anchor not found")
    source = source.replace(
        anchor,
        '\t(void)write(2, "WINTOSH_KQCHAN_RPC_ENTER\\n", 25);\n' + anchor,
        1,
    )
    anchor = '\tif (status < 0) {\n\t\tdbg_printf("evfilt_machport_open:'
    if anchor not in source:
        raise SystemExit("kqchan RPC return anchor not found")
    source = source.replace(
        anchor,
        '\t(void)write(2, "WINTOSH_KQCHAN_RPC_RETURN\\n", 26);\n' + anchor,
        1,
    )
    machport.write_text(source, encoding="utf-8", newline="")

print(f"DARLING_KQUEUE_ENTRY_TRACE_PATCHED={root}")
