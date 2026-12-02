#!/usr/bin/env python3
"""Add stderr markers to Darling's vchroot launcher for disposable probes."""

from pathlib import Path
import argparse


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="Darling source root")
    args = parser.parse_args()
    path = args.source / "src/vchroot/vchroot.c"
    text = path.read_text()
    replacements = [
        ("int main(int argc, const char** argv)\n{", "int main(int argc, const char** argv)\n{\n    write(2, \"WINTOSH_VCHROOT_MAIN_ENTER\\n\", sizeof(\"WINTOSH_VCHROOT_MAIN_ENTER\\n\") - 1);"),
        ("if (__darling_vchroot(dfd) < 0)\n\t{", "write(2, \"WINTOSH_VCHROOT_BEFORE_DARLING_VCHROOT\\n\", sizeof(\"WINTOSH_VCHROOT_BEFORE_DARLING_VCHROOT\\n\") - 1);\n\tif (__darling_vchroot(dfd) < 0)\n\t{"),
        ("close(dfd);", "write(2, \"WINTOSH_VCHROOT_AFTER_DARLING_VCHROOT\\n\", sizeof(\"WINTOSH_VCHROOT_AFTER_DARLING_VCHROOT\\n\") - 1);\n\tclose(dfd);"),
        ("execv(argv[2], (char * const *) argv+2);", "write(2, \"WINTOSH_VCHROOT_BEFORE_EXECV\\n\", sizeof(\"WINTOSH_VCHROOT_BEFORE_EXECV\\n\") - 1);\n\texecv(argv[2], (char * const *) argv+2);"),
    ]
    for old, new in replacements:
        if text.count(old) != 1:
            raise SystemExit(f"expected exactly one match for: {old.splitlines()[0]}")
        text = text.replace(old, new)
    path.write_text(text)
    print(f"instrumented {path}")


if __name__ == "__main__":
    main()
