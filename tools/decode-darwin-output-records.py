#!/usr/bin/env python3
"""Restore exact guest write(2) bytes from Darwin_Computa log records."""
import re
import sys


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: decode-darwin-output-records.py <log> <guest-pid>", file=sys.stderr)
        return 64
    log_path, guest_pid = sys.argv[1:]
    record = re.compile(rb"WINTOSH_GUEST_OUTPUT fd=([12]) pid=([0-9]+) len=([0-9]+) hex=([0-9a-f]*)")
    with open(log_path, "rb") as stream:
        for line in stream:
            match = record.search(line)
            if not match or match.group(2).decode() != guest_pid:
                continue
            payload = bytes.fromhex(match.group(4).decode())
            if len(payload) != int(match.group(3)):
                print("Invalid WintOS guest-output record length", file=sys.stderr)
                return 125
            output = sys.stdout.buffer if match.group(1) == b"1" else sys.stderr.buffer
            output.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
