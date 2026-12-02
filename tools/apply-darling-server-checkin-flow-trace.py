#!/usr/bin/env python3
"""Trace DarlingServer check-in validation and process/thread registration."""

import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-server-checkin-flow-trace.py <Darling-source>")

path = Path(sys.argv[1]) / "src/external/darlingserver/src/call.cpp"
source = path.read_text(encoding="utf-8")
marker = "WINTOSH_SERVER_CHECKIN_FLOW_TRACE"
if marker in source:
    print(f"DARLINGSERVER_CHECKIN_FLOW_TRACE_ALREADY_PRESENT={path}")
    raise SystemExit(0)

replacements = [
    (
        "\tif (requestMessage.uid() != serverUid) {",
        "\tfprintf(stderr, \"WINTOSH_SERVER_CHECKIN_FLOW_TRACE validated_uid_begin\\n\"); fflush(stderr);\n\tuid_t wintoshMessageUid = requestMessage.uid();\n\tfprintf(stderr, \"WINTOSH_SERVER_CHECKIN_FLOW_TRACE uid_values server=%u message=%u\\n\", static_cast<unsigned int>(serverUid), static_cast<unsigned int>(wintoshMessageUid)); fflush(stderr);\n\tif (wintoshMessageUid != serverUid) {",
    ),
    (
        "\tif ((header->number & DSERVER_CALL_UNMANAGED_FLAG) == 0) {",
        "\tfprintf(stderr, \"WINTOSH_SERVER_CHECKIN_FLOW_TRACE validated_uid_end\\n\"); fflush(stderr);\n\tif ((header->number & DSERVER_CALL_UNMANAGED_FLAG) == 0) {",
    ),
    (
        "\t\tprocess = processRegistry().registerIfAbsent(header->pid, [&]() {",
        "\t\tfprintf(stderr, \"WINTOSH_SERVER_CHECKIN_FLOW_TRACE process_register_begin pid=%u\\n\", static_cast<unsigned int>(header->pid)); fflush(stderr);\n\t\tprocess = processRegistry().registerIfAbsent(header->pid, [&]() {",
    ),
    (
        "\t\t});\n\n\t\tif (!process) {",
        "\t\t});\n\t\tfprintf(stderr, \"WINTOSH_SERVER_CHECKIN_FLOW_TRACE process_register_end present=%d\\n\", process ? 1 : 0); fflush(stderr);\n\n\t\tif (!process) {",
    ),
    (
        "\t\tthread = threadRegistry().registerIfAbsent(header->tid, [&]() {",
        "\t\tfprintf(stderr, \"WINTOSH_SERVER_CHECKIN_FLOW_TRACE thread_register_begin tid=%u\\n\", static_cast<unsigned int>(header->tid)); fflush(stderr);\n\t\tthread = threadRegistry().registerIfAbsent(header->tid, [&]() {",
    ),
    (
        "\t\t});\n\n\t\tif (!thread) {",
        "\t\t});\n\t\tfprintf(stderr, \"WINTOSH_SERVER_CHECKIN_FLOW_TRACE thread_register_end present=%d\\n\", thread ? 1 : 0); fflush(stderr);\n\n\t\tif (!thread) {",
    ),
]
for old, new in replacements:
    if source.count(old) != 1:
        raise SystemExit(f"check-in flow anchor not unique: {old!r}")
    source = source.replace(old, new, 1)

source = source.replace("#define _GNU_SOURCE 1", "#define _GNU_SOURCE 1\n/* WINTOSH_SERVER_CHECKIN_FLOW_TRACE */", 1)
path.write_text(source, encoding="utf-8", newline="")
print(f"DARLINGSERVER_CHECKIN_FLOW_TRACE_PATCHED={path}")
