#!/usr/bin/env python3
"""Add temporary Boxedwine signalfd flag/read markers for a WSL probe."""

from pathlib import Path
import argparse


def replace_once(text: str, old: str, new: str) -> str:
    if new in text:
        return text
    if text.count(old) != 1:
        raise SystemExit(f"expected exactly one source anchor: {old.splitlines()[0]}")
    return text.replace(old, new, 1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, help="Darwin_Computa source root")
    args = parser.parse_args()
    signal_path = args.root / "source/kernel/ksignal.cpp"
    signal_source = signal_path.read_text()
    signal_source = replace_once(
        signal_source,
        "    KThread* thread = KThread::currentThread();\n    while (true) {",
        "    KThread* thread = KThread::currentThread();\n"
        "    klog_fmt(\"WINTOSH_SIGNALFD_READ_ENTER blocking=%d mask=0x%x\", this->blocking, (U32)this->mask);\n"
        "    while (true) {",
    )
    signal_source = replace_once(
        signal_source,
        "        if (!this->blocking) {\n            break;\n        }",
        "        if (!this->blocking) {\n"
        "            klog_fmt(\"WINTOSH_SIGNALFD_READ_EMPTY_NONBLOCK\");\n"
        "            break;\n"
        "        }\n"
        "        klog_fmt(\"WINTOSH_SIGNALFD_READ_WAIT\");",
    )
    signal_source = replace_once(
        signal_source,
        "    s->blocking = (fd->accessFlags & K_O_NONBLOCK) == 0;\n    return fd->handle;",
        "    s->blocking = (fd->accessFlags & K_O_NONBLOCK) == 0;\n"
        "    klog_fmt(\"WINTOSH_SIGNALFD_CREATE fd=%d flags=0x%x access=0x%x blocking=%d\", fd->handle, flags, fd->accessFlags, s->blocking);\n"
        "    return fd->handle;",
    )
    signal_path.write_text(signal_source)
    print(f"instrumented {signal_path}")


if __name__ == "__main__":
    main()
