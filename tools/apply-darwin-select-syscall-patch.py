#!/usr/bin/env python3
"""Implement select through Darwin_Computa's existing kpoll engine."""
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-select-syscall-patch.py <syscall64.cpp>")

path = sys.argv[1]
with open(path, encoding="utf-8") as f:
    source = f.read()

if "// WINTOSH_SELECT_SYSCALL" not in source:
    anchor = "        case X64_SYS_pselect6: {\n            // pselect6(nfds, readfds*, writefds*, exceptfds*, timespec*, sigmask).\n"
    replacement = (
        "        case X64_SYS_select:\n"
        "        case X64_SYS_pselect6: {\n"
        "            // WINTOSH_SELECT_SYSCALL: select and pselect6 share Linux fd_set\n"
        "            // bitmaps and kpoll readiness. select has timeval semantics;\n"
        "            // pselect6 has timespec semantics and leaves its timeout unchanged.\n"
        "            const bool isSelect = nr == X64_SYS_select;\n"
        "            // pselect6(nfds, readfds*, writefds*, exceptfds*, timespec*, sigmask).\n"
    )
    if anchor not in source:
        raise SystemExit("pselect6 implementation anchor not found")
    source = source.replace(anchor, replacement, 1)

    timeout_anchor = (
        "            U32 timeoutMs;\n"
        "            if (tsAddr == 0) {\n"
        "                timeoutMs = 0xFFFFFFFFu;\n"
        "            } else {\n"
        "                U64 sec  = cpu->memory->readq(tsAddr);\n"
        "                U64 nsec = cpu->memory->readq(tsAddr + 8);\n"
        "                timeoutMs = (U32)(sec * 1000 + nsec / 1000000);\n"
        "            }\n"
    )
    timeout_replacement = (
        "            U32 timeoutMs;\n"
        "            U64 timeoutUs = 0;\n"
        "            const U64 timeoutStartUs = KSystem::getSystemTimeAsMicroSeconds();\n"
        "            if (tsAddr == 0) {\n"
        "                timeoutMs = 0xFFFFFFFFu;\n"
        "            } else {\n"
        "                S64 sec = (S64)cpu->memory->readq(tsAddr);\n"
        "                S64 sub = (S64)cpu->memory->readq(tsAddr + 8);\n"
        "                const S64 subLimit = isSelect ? 1000000 : 1000000000;\n"
        "                if (sec < 0 || sub < 0 || sub >= subLimit) { ret = (U64)-K_EINVAL; break; }\n"
        "                U64 subUs = isSelect ? (U64)sub : (U64)sub / 1000;\n"
        "                U64 subMs = isSelect ? ((U64)sub + 999) / 1000 : ((U64)sub + 999999) / 1000000;\n"
        "                if ((U64)sec > 0xEFFFFFFFULL / 1000) {\n"
        "                    timeoutMs = 0xEFFFFFFFu;\n"
        "                    timeoutUs = (U64)timeoutMs * 1000;\n"
        "                } else {\n"
        "                    U64 ms = (U64)sec * 1000 + subMs;\n"
        "                    if (ms >= 0xF0000000ULL) {\n"
        "                        timeoutMs = 0xEFFFFFFFu;\n"
        "                        timeoutUs = (U64)timeoutMs * 1000;\n"
        "                    } else {\n"
        "                        timeoutMs = (U32)ms;\n"
        "                        timeoutUs = (U64)sec * 1000000 + subUs;\n"
        "                    }\n"
        "                }\n"
        "            }\n"
    )
    if timeout_anchor not in source:
        raise SystemExit("pselect6 timeout conversion anchor not found")
    source = source.replace(timeout_anchor, timeout_replacement, 1)

    result_anchor = (
        "            if (efdsAddr) cpu->memory->memcpyToGuest(efdsAddr, outE, setBytes);\n"
        "            ret = (U64)readyCount;\n"
    )
    result_replacement = (
        "            if (efdsAddr) cpu->memory->memcpyToGuest(efdsAddr, outE, setBytes);\n"
        "            if (isSelect && tsAddr) {\n"
        "                U64 elapsedUs = KSystem::getSystemTimeAsMicroSeconds() - timeoutStartUs;\n"
        "                U64 remainingUs = elapsedUs >= timeoutUs ? 0 : timeoutUs - elapsedUs;\n"
        "                cpu->memory->writeq(tsAddr, remainingUs / 1000000);\n"
        "                cpu->memory->writeq(tsAddr + 8, remainingUs % 1000000);\n"
        "            }\n"
        "            ret = (U64)readyCount;\n"
    )
    if result_anchor not in source:
        raise SystemExit("pselect6 result anchor not found")
    source = source.replace(result_anchor, result_replacement, 1)

    stub = (
        "        case X64_SYS_select:\n"
        "            // select(nfds, readfds, writefds, exceptfds, timeout). Without\n"
        "            // real fd polling we cannot honor it; ENOSYS surfaces cleanly.\n"
        "            ret = (U64)-K_ENOSYS;\n"
        "            break;\n"
    )
    if stub not in source:
        raise SystemExit("unimplemented select syscall stub not found")
    source = source.replace(stub, "", 1)

old_read = "                if (rfdsAddr && (rev & (0x0001 | 0x0010 /*POLLHUP*/ ))) { outR[fd>>3] |= (1<<(fd&7)); readyCount++; }\n"
new_read = "                if (rev & 0x0020 /*POLLNVAL*/) { ret = (U64)-K_EBADF; break; }\n                bool fdReady = false;\n                if (rfdsAddr && (rev & (0x0001 | 0x0010 | 0x0008 /*POLLIN|POLLHUP|POLLERR*/))) { outR[fd>>3] |= (1<<(fd&7)); fdReady = true; }\n"
old_write = "                if (wfdsAddr && (rev & 0x0004)) { outW[fd>>3] |= (1<<(fd&7)); readyCount++; }\n"
new_write = "                if (wfdsAddr && (rev & (0x0004 | 0x0008 /*POLLOUT|POLLERR*/))) { outW[fd>>3] |= (1<<(fd&7)); fdReady = true; }\n"
old_except = "                if (efdsAddr && (rev & (0x0002 | 0x0008 /*POLLERR*/))) { outE[fd>>3] |= (1<<(fd&7)); readyCount++; }\n"
new_except = "                if (efdsAddr && (rev & 0x0002 /*POLLPRI*/)) { outE[fd>>3] |= (1<<(fd&7)); fdReady = true; }\n                if (fdReady) readyCount++;\n"
for old, new in ((old_read, new_read), (old_write, new_write), (old_except, new_except)):
    if old in source:
        source = source.replace(old, new, 1)
if "if (rev & 0x0020 /*POLLNVAL*/)" in source:
    anchor = "            for (U32 i = 0; i < npoll; i++) {\n"
    # Check the current loop is the select result translation before altering it.
    select_start = source.find("// Translate revents back into freshly-zeroed fd_sets")
    if select_start >= 0:
        loop_end = source.find("            }\n", select_start)
        loop = source[select_start:loop_end + len("            }\n")]
        if "if ((S64)ret < 0) break;" not in loop:
            source = source.replace("                if (fdReady) readyCount++;\n            }\n", "                if (fdReady) readyCount++;\n            }\n            if ((S64)ret < 0) break;\n", 1)

old_timeout = (
    "                U64 subUs = isSelect ? (U64)sub : (U64)sub / 1000;\n"
    "                U64 ms = (U64)sec * 1000 + (isSelect ? (U64)sub / 1000 : (U64)sub / 1000000);\n"
    "                if (ms >= 0xF0000000ULL) {\n"
    "                    timeoutMs = 0xEFFFFFFFu;\n"
    "                    timeoutUs = (U64)timeoutMs * 1000;\n"
    "                } else {\n"
    "                    timeoutMs = (U32)ms;\n"
    "                    timeoutUs = (U64)sec * 1000000 + subUs;\n"
    "                }\n"
)
new_timeout = (
    "                U64 subUs = isSelect ? (U64)sub : (U64)sub / 1000;\n"
    "                U64 subMs = isSelect ? ((U64)sub + 999) / 1000 : ((U64)sub + 999999) / 1000000;\n"
    "                if ((U64)sec > 0xEFFFFFFFULL / 1000) {\n"
    "                    timeoutMs = 0xEFFFFFFFu;\n"
    "                    timeoutUs = (U64)timeoutMs * 1000;\n"
    "                } else {\n"
    "                    U64 ms = (U64)sec * 1000 + subMs;\n"
    "                    if (ms >= 0xF0000000ULL) {\n"
    "                        timeoutMs = 0xEFFFFFFFu;\n"
    "                        timeoutUs = (U64)timeoutMs * 1000;\n"
    "                    } else {\n"
    "                        timeoutMs = (U32)ms;\n"
    "                        timeoutUs = (U64)sec * 1000000 + subUs;\n"
    "                    }\n"
    "                }\n"
)
if old_timeout in source:
    source = source.replace(old_timeout, new_timeout, 1)

with open(path, "w", encoding="utf-8", newline="") as f:
    f.write(source)
