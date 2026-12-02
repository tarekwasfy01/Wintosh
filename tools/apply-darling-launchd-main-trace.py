#!/usr/bin/env python3
"""Instrument launchd main stages for a disposable Darling startup probe."""

from pathlib import Path
import argparse


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="Darling source root")
    args = parser.parse_args()
    path = args.source / "src/launchd/src/launchd.c"
    text = path.read_text()
    edits = [
        ("main(int argc, char *const *argv)\n{", "main(int argc, char *const *argv)\n{\n\twrite(2, \"WINTOSH_LAUNCHD_MAIN_ENTER\\n\", sizeof(\"WINTOSH_LAUNCHD_MAIN_ENTER\\n\") - 1);"),
        ("\tlaunchd_runtime_init();", "\twrite(2, \"WINTOSH_LAUNCHD_BEFORE_RUNTIME_INIT\\n\", sizeof(\"WINTOSH_LAUNCHD_BEFORE_RUNTIME_INIT\\n\") - 1);\n\tlaunchd_runtime_init();\n\twrite(2, \"WINTOSH_LAUNCHD_AFTER_RUNTIME_INIT\\n\", sizeof(\"WINTOSH_LAUNCHD_AFTER_RUNTIME_INIT\\n\") - 1);"),
        ("\tmonitor_networking_state();\n\tjobmgr_init(sflag);", "\twrite(2, \"WINTOSH_LAUNCHD_BEFORE_NETWORK_MONITOR\\n\", sizeof(\"WINTOSH_LAUNCHD_BEFORE_NETWORK_MONITOR\\n\") - 1);\n\tmonitor_networking_state();\n\twrite(2, \"WINTOSH_LAUNCHD_AFTER_NETWORK_MONITOR\\n\", sizeof(\"WINTOSH_LAUNCHD_AFTER_NETWORK_MONITOR\\n\") - 1);\n\twrite(2, \"WINTOSH_LAUNCHD_BEFORE_JOBMGR_INIT\\n\", sizeof(\"WINTOSH_LAUNCHD_BEFORE_JOBMGR_INIT\\n\") - 1);\n\tjobmgr_init(sflag);\n\twrite(2, \"WINTOSH_LAUNCHD_AFTER_JOBMGR_INIT\\n\", sizeof(\"WINTOSH_LAUNCHD_AFTER_JOBMGR_INIT\\n\") - 1);"),
        ("\tlaunchd_runtime_init2();\n\tlaunchd_runtime();", "\twrite(2, \"WINTOSH_LAUNCHD_BEFORE_RUNTIME_INIT2\\n\", sizeof(\"WINTOSH_LAUNCHD_BEFORE_RUNTIME_INIT2\\n\") - 1);\n\tlaunchd_runtime_init2();\n\twrite(2, \"WINTOSH_LAUNCHD_BEFORE_RUNTIME_LOOP\\n\", sizeof(\"WINTOSH_LAUNCHD_BEFORE_RUNTIME_LOOP\\n\") - 1);\n\tlaunchd_runtime();"),
    ]
    for old, new in edits:
        if text.count(old) != 1:
            raise SystemExit(f"expected exactly one match: {old.splitlines()[0]}")
        text = text.replace(old, new)
    path.write_text(text)
    print(f"instrumented {path}")


if __name__ == "__main__":
    main()
