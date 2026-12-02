#!/usr/bin/env python3
"""Create a ZIP overlay with selected Mach-O files stripped of CI-only RPATHs."""

from __future__ import annotations

import argparse
import struct
import sys
import zipfile

LC_RPATH = 0x8000001C
LC_CODE_SIGNATURE = 0x1D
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


def patch_thin(image: bytearray, base: int, length: int) -> int:
    header = MACH_MAGICS.get(bytes(image[base : base + 4]))
    if header is None:
        return 0
    endian, word_size = header
    header_size = 32 if word_size == 8 else 28
    if length < header_size:
        raise ValueError("truncated Mach-O header")
    command_count, command_bytes = struct.unpack_from(endian + "II", image, base + 16)
    table = base + header_size
    table_end = table + command_bytes
    if command_count > 100_000 or table_end > base + length:
        raise ValueError("invalid Mach-O load-command table")

    commands = []
    offset = table
    for _ in range(command_count):
        if offset + 8 > table_end:
            raise ValueError("truncated Mach-O load command")
        command, size = struct.unpack_from(endian + "II", image, offset)
        if size < 8 or offset + size > table_end:
            raise ValueError("invalid Mach-O load-command size")
        raw = bytes(image[offset : offset + size])
        path = None
        if command == LC_RPATH:
            if size < 12:
                raise ValueError("short LC_RPATH command")
            string_offset = struct.unpack_from(endian + "I", raw, 8)[0]
            if not 12 <= string_offset < size:
                raise ValueError("invalid LC_RPATH string offset")
            path = raw[string_offset:].split(b"\0", 1)[0].decode("utf-8", "replace")
        commands.append((command, raw, path))
        offset += size

    remove = [
        item for item in commands
        if item[0] == LC_RPATH and item[2] and item[2].startswith(CI_BUILD_ROOT)
    ]
    if not remove:
        return 0
    if any(command == LC_CODE_SIGNATURE for command, _, _ in commands):
        raise ValueError("refusing to alter a Mach-O with LC_CODE_SIGNATURE")

    kept = [raw for command, raw, path in commands if not (
        command == LC_RPATH and path and path.startswith(CI_BUILD_ROOT)
    )]
    rebuilt = b"".join(kept)
    image[table : table + len(rebuilt)] = rebuilt
    image[table + len(rebuilt) : table_end] = bytes(command_bytes - len(rebuilt))
    struct.pack_into(endian + "II", image, base + 16, len(kept), len(rebuilt))
    return len(remove)


def patch_image(raw: bytes) -> tuple[bytes, int]:
    image = bytearray(raw)
    if bytes(image[:4]) in MACH_MAGICS:
        count = patch_thin(image, 0, len(image))
        return bytes(image), count
    fat = FAT_MAGICS.get(bytes(image[:4]))
    if fat is None:
        raise ValueError("selected archive member is not Mach-O")
    endian, is_64 = fat
    if len(image) < 8:
        raise ValueError("truncated fat Mach-O header")
    architecture_count = struct.unpack_from(endian + "I", image, 4)[0]
    if architecture_count > 4096:
        raise ValueError("invalid fat Mach-O architecture count")
    count = 0
    offset = 8
    for _ in range(architecture_count):
        if is_64:
            if offset + 32 > len(image):
                raise ValueError("truncated fat Mach-O architecture table")
            _, _, slice_offset, slice_size, _ = struct.unpack_from(endian + "IIQQI", image, offset)
            offset += 32
        else:
            if offset + 20 > len(image):
                raise ValueError("truncated fat Mach-O architecture table")
            _, _, slice_offset, slice_size, _ = struct.unpack_from(endian + "IIIII", image, offset)
            offset += 20
        if slice_offset + slice_size > len(image):
            raise ValueError("fat Mach-O slice exceeds file bounds")
        count += patch_thin(image, slice_offset, slice_size)
    return bytes(image), count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_zip")
    parser.add_argument("output_overlay_zip")
    parser.add_argument("members", nargs="+", help="exact ZIP member paths to patch")
    args = parser.parse_args()

    requested = set(args.members)
    found = set()
    total = 0
    try:
        with zipfile.ZipFile(args.input_zip) as source, zipfile.ZipFile(
            args.output_overlay_zip, "w", compression=zipfile.ZIP_DEFLATED
        ) as output:
            # Use the last matching entry, which is the visible member when a ZIP
            # contains duplicates; overlay files retain their original guest path.
            selected = {}
            for info in source.infolist():
                if info.filename in requested:
                    selected[info.filename] = info
            missing = requested - set(selected)
            if missing:
                raise ValueError("ZIP members not found: " + ", ".join(sorted(missing)))
            for name, info in selected.items():
                patched, removed = patch_image(source.read(info))
                if removed == 0:
                    raise ValueError(f"no CI-only LC_RPATH found in {name}")
                output.writestr(name, patched)
                found.add(name)
                total += removed
    except (OSError, zipfile.BadZipFile, ValueError, struct.error) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"Overlay members: {len(found)}")
    print(f"Removed CI-only LC_RPATH commands: {total}")
    print(f"Output: {args.output_overlay_zip}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
