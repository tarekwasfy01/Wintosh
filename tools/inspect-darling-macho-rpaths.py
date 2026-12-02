#!/usr/bin/env python3
"""Report non-portable LC_RPATH entries in a Darling rootfs ZIP."""

from __future__ import annotations

import argparse
import collections
import struct
import sys
import zipfile

LC_RPATH = 0x8000001C
CI_BUILD_ROOT = "/home/runner/work/darling/darling/debbuild"

MACH_MAGICS = {
    bytes.fromhex("cefaedfe"): ("<", 4),
    bytes.fromhex("cffaedfe"): ("<", 8),
    bytes.fromhex("feedface"): (">", 4),
    bytes.fromhex("feedfacf"): (">", 8),
}
FAT_MAGICS = {
    bytes.fromhex("cafebabe"): (">", False),
    bytes.fromhex("bebafeca"): ("<", False),
    bytes.fromhex("cafebabf"): (">", True),
    bytes.fromhex("bfbafeca"): ("<", True),
}


def macho_rpaths(data: bytes) -> list[str]:
    """Read LC_RPATH strings in one thin Mach-O slice."""
    header = MACH_MAGICS.get(data[:4])
    if header is None:
        return []

    endian, word_size = header
    if len(data) < (32 if word_size == 8 else 28):
        raise ValueError("truncated Mach-O header")
    command_count, command_bytes = struct.unpack_from(endian + "II", data, 16)
    offset = 32 if word_size == 8 else 28
    end = offset + command_bytes
    if command_count > 100_000 or end > len(data):
        raise ValueError("invalid Mach-O load-command table")

    result = []
    for _ in range(command_count):
        if offset + 8 > end:
            raise ValueError("truncated Mach-O load command")
        command, size = struct.unpack_from(endian + "II", data, offset)
        if size < 8 or offset + size > end:
            raise ValueError("invalid Mach-O load-command size")
        if command == LC_RPATH:
            if size < 12:
                raise ValueError("short LC_RPATH command")
            string_offset = struct.unpack_from(endian + "I", data, offset + 8)[0]
            if not 12 <= string_offset < size:
                raise ValueError("invalid LC_RPATH string offset")
            raw = data[offset + string_offset : offset + size].split(b"\0", 1)[0]
            result.append(raw.decode("utf-8", errors="replace"))
        offset += size
    return result


def all_rpaths(data: bytes) -> list[str]:
    """Read rpaths from thin or fat Mach-O data."""
    thin = macho_rpaths(data)
    if thin or data[:4] not in FAT_MAGICS:
        return thin

    endian, is_64 = FAT_MAGICS[data[:4]]
    if len(data) < 8:
        raise ValueError("truncated fat Mach-O header")
    count = struct.unpack_from(endian + "I", data, 4)[0]
    if count > 4096:
        raise ValueError("invalid fat Mach-O architecture count")
    offset = 8
    result = []
    for _ in range(count):
        entry_size = 32 if is_64 else 20
        if offset + entry_size > len(data):
            raise ValueError("truncated fat Mach-O architecture table")
        if is_64:
            _, _, slice_offset, slice_size, _ = struct.unpack_from(
                endian + "IIQQI", data, offset
            )
        else:
            _, _, slice_offset, slice_size, _ = struct.unpack_from(
                endian + "IIIII", data, offset
            )
        if slice_offset + slice_size > len(data):
            raise ValueError("fat Mach-O slice exceeds file bounds")
        result.extend(macho_rpaths(data[slice_offset : slice_offset + slice_size]))
        offset += entry_size
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rootfs_zip", help="Darling rootfs archive, usually darling.zip")
    parser.add_argument("--list", action="store_true", help="list affected archive members")
    args = parser.parse_args()

    affected = collections.defaultdict(list)
    parse_errors = []
    try:
        with zipfile.ZipFile(args.rootfs_zip) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                try:
                    paths = all_rpaths(archive.read(info))
                except (ValueError, struct.error) as error:
                    parse_errors.append((info.filename, str(error)))
                    continue
                for path in paths:
                    if path.startswith(CI_BUILD_ROOT):
                        affected[info.filename].append(path)
    except (OSError, zipfile.BadZipFile) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    command_count = sum(len(paths) for paths in affected.values())
    print(f"Mach-O archive members with CI-build LC_RPATH: {len(affected)}")
    print(f"Affected LC_RPATH commands: {command_count}")
    print(f"Distinct embedded CI paths: {len({p for ps in affected.values() for p in ps})}")
    print(f"Mach-O parse errors: {len(parse_errors)}")
    if args.list:
        for name in sorted(affected):
            print(name)
    for name, error in parse_errors[:20]:
        print(f"parse warning: {name}: {error}", file=sys.stderr)
    return 1 if parse_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
