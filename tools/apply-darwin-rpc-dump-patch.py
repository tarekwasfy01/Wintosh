#!/usr/bin/env python3
"""Add opt-in raw RPC payload logging to the Darwin_Computa x64 send path."""

import sys


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-rpc-dump-patch.py <Darwin_Computa>/source/kernel/syscall64.cpp")

path = sys.argv[1]
with open(path, encoding="utf-8") as source_file:
    source = source_file.read()

# Older development builds may already contain an experimental call-31 ABI
# rewrite. Strip that block before building so stale WSL source cannot keep
# applying an unverified transformation. Raw logging below remains opt-in.
compat_start = "    // WINTOSH_KQCHAN_PROC_OPEN_COMPAT:"
if compat_start in source:
    compat_end = "    // BW64_RPCSEND: log the darlingserver RPC call number this thread is sending."
    start = source.index(compat_start)
    end = source.find(compat_end, start)
    if end < 0:
        raise SystemExit("Found an incomplete legacy kqueue adapter; inspect syscall64.cpp manually")
    source = source[:start] + source[end:]

send_anchor = '''        klog_fmt("RPCSEND pid=%d tid=%d fd=0x%llx callnum=%u len=%u",
                 (int)(cpu->thread->process ? cpu->thread->process->id : -1),
                 (int)cpu->thread->id, (unsigned long long)fd,
                 (unsigned)callnum, (unsigned)total);
    }
'''
send_replacement = send_anchor + '''    // Opt-in byte dump used to compare guest RPC structs with Darlingserver.
    if (getenv("BW64_RPCDUMP") && total >= 16 && cpu->thread) {
        char bytes[2 * 64 + 1];
        static const char hex[] = "0123456789abcdef";
        U32 count = total < 64 ? total : 64;
        for (U32 i = 0; i < count; ++i) {
            U8 value = m32->readb(dataAddr + i);
            bytes[2 * i] = hex[value >> 4];
            bytes[2 * i + 1] = hex[value & 15];
        }
        bytes[2 * count] = 0;
        klog_fmt("RPCDUMP pid=%d tid=%d callnum=%u len=%u bytes=%s",
                 (int)(cpu->thread->process ? cpu->thread->process->id : -1),
                 (int)cpu->thread->id, (unsigned)m32->readd(dataAddr),
                 (unsigned)total, bytes);
    }
'''

if "RPCDUMP pid=%d tid=%d" not in source:
    if send_anchor not in source:
        raise SystemExit("Darling RPCSEND instrumentation anchor not found; inspect source revision")
    source = source.replace(send_anchor, send_replacement, 1)

recv_anchor = '''    U32 rc = krecvmsg(thread, (U32)fd, base + MSG_SCRATCH_HDR, (U32)flags);
'''
recv_replacement = recv_anchor + '''    // Dump the raw Darlingserver reply header/body for a matching call trace.
    if (getenv("BW64_RPCDUMP") && fd >= 0x2000 && rc > 0 && cpu->thread) {
        char bytes[2 * 64 + 1];
        static const char hex[] = "0123456789abcdef";
        U32 count = rc < 64 ? rc : 64;
        for (U32 i = 0; i < count; ++i) {
            U8 value = m32->readb(dataAddr + i);
            bytes[2 * i] = hex[value >> 4];
            bytes[2 * i + 1] = hex[value & 15];
        }
        bytes[2 * count] = 0;
        klog_fmt("RPCREPLY pid=%d tid=%d len=%u bytes=%s",
                 (int)(cpu->thread->process ? cpu->thread->process->id : -1),
                 (int)cpu->thread->id, (unsigned)count, bytes);
    }
'''
if "RPCREPLY pid=%d tid=%d" not in source:
    if recv_anchor not in source:
        raise SystemExit("Darling recvmsg instrumentation anchor not found; inspect source revision")
    source = source.replace(recv_anchor, recv_replacement, 1)

with open(path, "w", encoding="utf-8", newline="") as output:
    output.write(source)
