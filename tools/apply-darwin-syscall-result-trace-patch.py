#!/usr/bin/env python3
"""Add opt-in return-value records for event-related Darwin_Computa syscalls."""

import sys


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-syscall-result-trace-patch.py <Darwin_Computa>/source/kernel/syscall64.cpp")

path = sys.argv[1]
with open(path, encoding="utf-8") as source_file:
    source = source_file.read()

marker = "// WINTOSH_SYSCALL_RESULT_TRACE"
if marker not in source:
    anchor = """    // execve (and any future blocking/restart paths) return -K_CONTINUE to mean
    // \"the new image / restart already set the registers — do NOT overwrite RAX
    // with this sentinel.\" Mirrors the 32-bit dispatcher (syscall.cpp).
"""
    block = """    // WINTOSH_SYSCALL_RESULT_TRACE: opt-in results for event and path probes.
    // Restrict output to one explicitly selected guest PID and syscalls that
    // back kqueue waits/registration or launchd's /var/log availability check.
    if (getenv(\"BW64_SYSTRACE_RET\") && cpu->thread && cpu->thread->process) {
        static const char* tracePidEnv = getenv(\"BW64_TRACEPID\");
        static const int tracePid = tracePidEnv ? atoi(tracePidEnv) : -1;
        const U32 sc = (U32)nr;
        const bool relevant = sc == 7 || sc == 23 || sc == 72 || sc == 202 ||
            sc == 232 || sc == 233 || sc == 253 || sc == 254 || sc == 255 ||
            sc == 256 || sc == 270 || sc == 271 || sc == 281 || sc == 291;
        if ((int)cpu->thread->process->id == tracePid && relevant) {
            klog_fmt(\"SYS64RET [pid=%d tid=%d] #%llu %s result=%lld hex=0x%llx\",
                     (int)cpu->thread->process->id, (int)cpu->thread->id,
                     (unsigned long long)nr, x64SyscallName(nr), (long long)(S64)ret,
                     (unsigned long long)ret);
        }
    }

""" + anchor
    if anchor not in source:
        raise SystemExit("x64 syscall return boundary not found; inspect syscall64.cpp")
    source = source.replace(anchor, block, 1)

with open(path, "w", encoding="utf-8", newline="") as output:
    output.write(source)
