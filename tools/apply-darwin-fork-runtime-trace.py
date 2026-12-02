#!/usr/bin/env python3
"""Add temporary host-kernel markers around Darwin_Computa's x64 fork path."""

from pathlib import Path
import argparse


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, help="Darwin_Computa source root")
    args = parser.parse_args()
    path = args.root / "source/kernel/kprocess.cpp"
    text = path.read_text()
    edits = [
        ("U32 KProcess::clone364(KThread* thread, U64 argsAddr, U64 size) {", "U32 KProcess::clone364(KThread* thread, U64 argsAddr, U64 size) {\n    klog_fmt(\"WINTOSH_CLONE3_ENTER pid=%u tid=%u size=%u\", this->id, thread ? thread->id : 0, (U32)size);"),
        ("    U64 tls         = this->memory64->readq(argsAddr + 56);\n    // clone3 passes", "    U64 tls         = this->memory64->readq(argsAddr + 56);\n    klog_fmt(\"WINTOSH_CLONE3_FLAGS pid=%u flags=0x%llx stack=0x%llx\", this->id, (unsigned long long)flags, (unsigned long long)stack);\n    // clone3 passes"),
        ("    return clone64(thread, flags, stack + stack_size, parent_tid, tls, child_tid);", "    U32 result = clone64(thread, flags, stack + stack_size, parent_tid, tls, child_tid);\n    klog_fmt(\"WINTOSH_CLONE3_RETURN pid=%u result=%u\", this->id, result);\n    return result;"),
        ("U32 KProcess::forkProcess64(KThread* thread, U64 flags, U64 ctid, U64 ptid) {", "U32 KProcess::forkProcess64(KThread* thread, U64 flags, U64 ctid, U64 ptid) {\n    klog_fmt(\"WINTOSH_FORK64_ENTER pid=%u tid=%u flags=0x%llx\", this->id, thread ? thread->id : 0, (unsigned long long)flags);"),
        ("    newProcess->memory64->cloneFrom(this->memory64);", "    newProcess->memory64->cloneFrom(this->memory64);\n    klog_fmt(\"WINTOSH_FORK64_MEMORY_COPIED parent=%u child=%u\", this->id, newProcess->id);"),
        ("    scheduleThread(newThread);\n    return callerSeesGlobalPid ? newProcess->id", "    klog_fmt(\"WINTOSH_FORK64_BEFORE_SCHEDULE parent=%u child=%u tid=%u\", this->id, newProcess->id, newThread->id);\n    scheduleThread(newThread);\n    klog_fmt(\"WINTOSH_FORK64_AFTER_SCHEDULE parent=%u child=%u tid=%u\", this->id, newProcess->id, newThread->id);\n    return callerSeesGlobalPid ? newProcess->id"),
    ]
    for old, new in edits:
        if new in text:
            continue
        if text.count(old) != 1:
            raise SystemExit(f"expected exactly one fork trace anchor: {old.splitlines()[0]}")
        text = text.replace(old, new, 1)
    path.write_text(text)
    print(f"instrumented {path}")


if __name__ == "__main__":
    main()
