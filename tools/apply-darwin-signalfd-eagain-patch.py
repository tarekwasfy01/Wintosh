#!/usr/bin/env python3
"""Make empty nonblocking signalfd reads return Linux-compatible EAGAIN."""

from pathlib import Path
import argparse


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="Darwin_Computa source/kernel/ksignal.cpp")
    args = parser.parse_args()
    path = args.source
    text = path.read_text()
    old_variants = [
        """        if (!this->blocking) {
            break;
        }""",
        """        if (!this->blocking) {
            klog_fmt("WINTOSH_SIGNALFD_READ_EMPTY_NONBLOCK");
            break;
        }""",
    ]
    new = """        if (!this->blocking) {
            // Linux signalfd returns EAGAIN when nonblocking and no signal is pending.
            // Returning 0 looks like EOF and makes libkqueue reject an empty reset read.
            return -K_EAGAIN;
        }"""
    # Do not require a byte-for-byte match of the whole comment block: source
    # checkouts may differ in comments/line endings while retaining this exact
    # semantic marker inside KSignal::readNative.
    if (
        "WINTOSH_SIGNALFD_READ_EMPTY_NONBLOCK" in text
        and "return -K_EAGAIN;" in text
    ):
        print(f"DARWIN_SIGNALFD_EAGAIN_PATCH=already-applied:{path}")
        return
    old = next((candidate for candidate in old_variants if text.count(candidate) == 1), None)
    if old is None:
        raise SystemExit("KSignal::readNative nonblocking return anchor not found exactly once")
    if "WINTOSH_SIGNALFD_READ_EMPTY_NONBLOCK" in old:
        new = new.replace(
            "            // Linux signalfd",
            "            klog_fmt(\"WINTOSH_SIGNALFD_READ_EMPTY_NONBLOCK\");\n"
            "            // Linux signalfd",
        )
    path.write_text(text.replace(old, new, 1))
    print(f"DARWIN_SIGNALFD_EAGAIN_PATCH=applied:{path}")


if __name__ == "__main__":
    main()
