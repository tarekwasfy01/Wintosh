#!/usr/bin/env python3
"""Refresh EPOLLET suppression state before internal_poll blocks again."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-epoll-edge-fix-patch.py <source/kernel/kpoll.cpp>")

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
marker = "WINTOSH_EPOLL_EDGE_REARM"
if marker not in source:
    anchor = """        if (timeout==0) {
            clearPollData(thread, firstData, count);
"""
    replacement = """        // WINTOSH_EPOLL_EDGE_REARM: update the edge baseline before sleeping.
        // A level-triggered bit may remain asserted while a different bit falls
        // (for example a dgram socket stays writable after its read queue drains).
        // If that stale bit remains in suppress, the next rising POLLIN edge is
        // hidden forever inside this same internal_poll call.
        for (U32 i = 0; i < count; ++i) {
            if (firstData[i].suppress != 0) {
                firstData[i].suppress = firstData[i].revents;
            }
        }
        if (timeout==0) {
            clearPollData(thread, firstData, count);
"""
    if anchor not in source:
        raise SystemExit("internal_poll timeout pre-wait anchor not found")
    source = source.replace(anchor, replacement, 1)

path.write_text(source, encoding="utf-8", newline="")
print(f"DARWIN_EPOLL_EDGE_REARM_PATCHED={path}")
