#!/usr/bin/env python3
"""Trace guest Mach message headers in a disposable DarlingServer build."""

import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-mach-rpc-argument-trace.py <DarlingServer-build>")

path = Path(sys.argv[1]) / "internal-include/darlingserver/rpc.internal.h"
source = path.read_text(encoding="utf-8")
marker = "WINTOSH_MACH_RPC_ARGUMENT_TRACE"
if marker not in source:
    old = """\tvoid DarlingServer::Call::MachMsgOverwrite::processCall() { \\
\t\tThread::syscallReturn(dtape_mach_msg_overwrite(_body.msg, _body.option, _body.send_size, _body.rcv_size, _body.rcv_name, _body.timeout, _body.priority, _body.rcv_msg)); \\
\t}; \\
"""
    new = """\tvoid DarlingServer::Call::MachMsgOverwrite::processCall() { \\
\t\tif (auto traceThread = _thread.lock()) { \\
\t\t\tuint32_t machHeader[6] = {}; \\
\t\t\tauto traceProcess = traceThread->process(); \\
\t\t\tif (traceProcess && traceProcess->readMemory(_body.msg, machHeader, sizeof(machHeader))) { \\
\t\t\t\tfprintf(stderr, \"WINTOSH_MACH_RPC_ARGUMENT_TRACE bits=0x%x size=%u remote=%u local=%u voucher=%u id=%d option=0x%x send=%u recv=%u rcv_name=%u\\n\", machHeader[0], machHeader[1], machHeader[2], machHeader[3], machHeader[4], (int32_t)machHeader[5], (unsigned)_body.option, (unsigned)_body.send_size, (unsigned)_body.rcv_size, (unsigned)_body.rcv_name); \\
\t\t\t\tfflush(stderr); \\
\t\t\t} \\
\t\t} \\
\t\tThread::syscallReturn(dtape_mach_msg_overwrite(_body.msg, _body.option, _body.send_size, _body.rcv_size, _body.rcv_name, _body.timeout, _body.priority, _body.rcv_msg)); \\
\t}; \\
"""
    if old not in source:
        raise SystemExit("MachMsgOverwrite generated-source anchor not found")
    path.write_text(source.replace(old, new, 1), encoding="utf-8", newline="")
    print(f"DARLING_MACH_RPC_ARGUMENT_TRACE_PATCHED={path}")
