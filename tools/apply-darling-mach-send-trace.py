#!/usr/bin/env python3
"""Instrument invalid Mach destinations in a disposable DarlingServer source tree."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-mach-send-trace.py <DarlingServer-source>")

path = Path(sys.argv[1]) / "duct-tape/xnu/osfmk/ipc/ipc_kmsg.c"
source = path.read_text(encoding="utf-8")
marker = "WINTOSH_MACH_SEND_INVALID_DEST_TRACE"
if marker not in source:
    invalid_name = """\tif (!MACH_PORT_VALID(dest_name)) {
\t\treturn MACH_SEND_INVALID_DEST;
\t}
"""
    invalid_name_trace = """\tif (!MACH_PORT_VALID(dest_name)) {
\t\tkprintf(\"WINTOSH_MACH_SEND_INVALID_DEST_TRACE null-name dest=%u reply=%u bits=0x%x id=%d\\n\", dest_name, reply_name, msg->msgh_bits, msg->msgh_id);
\t\treturn MACH_SEND_INVALID_DEST;
\t}
"""
    if invalid_name not in source:
        raise SystemExit("Mach invalid destination-name check anchor not found")
    source = source.replace(invalid_name, invalid_name_trace, 1)

    invalid_entry = """invalid_dest:
\tis_write_unlock(space);
"""
    invalid_entry_trace = """invalid_dest:
\tkprintf(\"WINTOSH_MACH_SEND_INVALID_DEST_TRACE missing-right dest=%u reply=%u bits=0x%x id=%d\\n\", dest_name, reply_name, msg->msgh_bits, msg->msgh_id);
\tis_write_unlock(space);
"""
    if invalid_entry not in source:
        raise SystemExit("Mach invalid destination-entry label not found")
    source = source.replace(invalid_entry, invalid_entry_trace, 1)

path.write_text(source, encoding="utf-8", newline="")
print(f"DARLING_MACH_SEND_TRACE_PATCHED={path}")
