#!/usr/bin/env python3
"""Trace dispatch queue decisions in a disposable DarlingServer source tree."""

import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-server-dispatch-queue-trace.py <DarlingServer-source>")

path = Path(sys.argv[1]) / "src" / "server.cpp"
source = path.read_text(encoding="utf-8")
marker = "WINTOSH_DISPATCH_QUEUE_TRACE"
if marker not in source:
    old = '''				if (call) {
					auto thread = call->thread();
					runningInline = true;
					bool ranInline = _workQueue.tryRunInline(thread);
					runningInline = false;
					if (!ranInline) {
						_workQueue.push(std::move(thread));
					}
				}'''
    new = '''				if (call) {
					auto thread = call->thread();
					fprintf(stderr, "WINTOSH_DISPATCH_QUEUE_TRACE before id=%u tid=%d\\n", static_cast<unsigned int>(call->number()), thread ? thread->id() : -1); fflush(stderr);
					runningInline = true;
					bool ranInline = _workQueue.tryRunInline(thread);
					runningInline = false;
					fprintf(stderr, "WINTOSH_DISPATCH_QUEUE_TRACE inline=%d id=%u\\n", ranInline, static_cast<unsigned int>(call->number())); fflush(stderr);
					if (!ranInline) {
						_workQueue.push(std::move(thread));
						fprintf(stderr, "WINTOSH_DISPATCH_QUEUE_TRACE queued id=%u\\n", static_cast<unsigned int>(call->number())); fflush(stderr);
					}
				}'''
    if old not in source:
        raise SystemExit("server dispatch queue anchor not found")
    path.write_text(source.replace(old, new, 1), encoding="utf-8", newline="")

print(f"DARLINGSERVER_DISPATCH_QUEUE_TRACE_PATCHED={path}")
