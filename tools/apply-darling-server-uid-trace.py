#!/usr/bin/env python3
"""Log the exact credential values used by DarlingServer's check-in gate."""
import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-server-uid-trace.py <Darling-source>")
path = Path(sys.argv[1]) / "src/external/darlingserver/src/call.cpp"
source = path.read_text(encoding="utf-8")
if "WINTOSH_SERVER_UID_VALUES" in source:
    raise SystemExit(0)
old = "\tfprintf(stderr, \"WINTOSH_SERVER_CHECKIN_FLOW_TRACE validated_uid_begin\\n\"); fflush(stderr);\n\tif (requestMessage.uid() != serverUid) {"
new = "\tfprintf(stderr, \"WINTOSH_SERVER_CHECKIN_FLOW_TRACE validated_uid_begin\\n\"); fflush(stderr);\n\tuid_t wintoshMessageUid = requestMessage.uid();\n\tfprintf(stderr, \"WINTOSH_SERVER_UID_VALUES server=%u message=%u\\n\", static_cast<unsigned int>(serverUid), static_cast<unsigned int>(wintoshMessageUid)); fflush(stderr);\n\tif (wintoshMessageUid != serverUid) {"
if source.count(old) != 1:
    raise SystemExit("UID trace anchor not found exactly once")
path.write_text(source.replace(old, new, 1), encoding="utf-8", newline="")
print(f"DARLINGSERVER_UID_TRACE_PATCHED={path}")
