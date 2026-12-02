#!/usr/bin/env python3
"""Log guest and host identities at DarlingServer RPC/check-in boundaries."""

import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-server-checkin-identity-trace.py <Darling-source>")

path = Path(sys.argv[1]) / "src/external/darlingserver/src/call.cpp"
source = path.read_text(encoding="utf-8")
if "WINTOSH_SERVER_CHECKIN_IDENTITY" in source:
    print(f"DARLINGSERVER_CHECKIN_IDENTITY_TRACE_ALREADY_PRESENT={path}")
    raise SystemExit(0)

anchor = "\tdserver_rpc_callhdr_t* header = reinterpret_cast<dserver_rpc_callhdr_t*>(requestMessage.data().data());\n\tstd::shared_ptr<Call> result = nullptr;"
replacement = '''\tdserver_rpc_callhdr_t* header = reinterpret_cast<dserver_rpc_callhdr_t*>(requestMessage.data().data());
\tfprintf(stderr, "WINTOSH_SERVER_RPC_IDENTITY call=%u guest_pid=%u guest_tid=%u peer_pid=%d peer_uid=%u arch=%u\\n",
\t\tstatic_cast<unsigned int>(header->number), static_cast<unsigned int>(header->pid),
\t\tstatic_cast<unsigned int>(header->tid), static_cast<int>(requestMessage.pid()),
\t\tstatic_cast<unsigned int>(requestMessage.uid()), static_cast<unsigned int>(header->architecture));
\tfflush(stderr);
\tstd::shared_ptr<Call> result = nullptr;'''
if source.count(anchor) != 1:
    raise SystemExit("DarlingServer RPC identity anchor not found exactly once")
source = source.replace(anchor, replacement, 1)

anchor = "\t\t\tif (header->number == dserver_callnum_checkin) {\n\t\t\t\tauto checkinCall = reinterpret_cast<dserver_rpc_call_checkin_t*>(header);"
replacement = '''\t\t\tif (header->number == dserver_callnum_checkin) {
\t\t\t\tauto checkinCall = reinterpret_cast<dserver_rpc_call_checkin_t*>(header);
\t\t\t\tfprintf(stderr, "WINTOSH_SERVER_CHECKIN_IDENTITY guest_pid=%u guest_tid=%u peer_pid=%d is_fork=%u pipe_index=%d\\n",
\t\t\t\t\tstatic_cast<unsigned int>(header->pid), static_cast<unsigned int>(header->tid),
\t\t\t\t\tstatic_cast<int>(requestMessage.pid()), static_cast<unsigned int>(checkinCall->body.is_fork),
\t\t\t\t\tstatic_cast<int>(checkinCall->body.lifetime_listener_pipe));
\t\t\t\tfflush(stderr);'''
if source.count(anchor) < 1:
    raise SystemExit("DarlingServer check-in identity anchor not found")
source = source.replace(anchor, replacement, 1)

anchor = "\t\tif (process->id() != requestMessage.pid()) {\n\t\t\tthrow std::runtime_error(\"System-reported message PID != darlingserver-recorded PID\");"
replacement = '''\t\tif (process->id() != requestMessage.pid()) {
\t\t\tfprintf(stderr, "WINTOSH_SERVER_PID_MISMATCH guest_pid=%u guest_tid=%u process_pid=%d peer_pid=%d\\n",
\t\t\t\tstatic_cast<unsigned int>(header->pid), static_cast<unsigned int>(header->tid),
\t\t\t\tstatic_cast<int>(process->id()), static_cast<int>(requestMessage.pid()));
\t\t\tfflush(stderr);
\t\t\tthrow std::runtime_error("System-reported message PID != darlingserver-recorded PID");'''
if source.count(anchor) != 1:
    raise SystemExit("DarlingServer PID mismatch anchor not found exactly once")
source = source.replace(anchor, replacement, 1)

path.write_text(source, encoding="utf-8", newline="")
print(f"DARLINGSERVER_CHECKIN_IDENTITY_TRACE_PATCHED={path}")
