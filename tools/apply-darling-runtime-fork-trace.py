#!/usr/bin/env python3
"""Trace each preparation step in Darling launchd's runtime_fork()."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-runtime-fork-trace.py <Darling-source>")

path = Path(sys.argv[1]) / "src/launchd/src/runtime.c"
source = path.read_text(encoding="utf-8")
if "WINTOSH_RUNTIME_FORK_TRACE" in source:
    print(f"DARLING_RUNTIME_FORK_TRACE_ALREADY_PRESENT={path}")
    raise SystemExit(0)

replacements = [
    ("\t(void)os_assumes_zero(launchd_mport_make_send(bsport));", "\t(void)os_assumes_zero(launchd_mport_make_send(bsport));\n\twrite(2, \"WINTOSH_RUNTIME_FORK_AFTER_MAKE_SEND\\n\", sizeof(\"WINTOSH_RUNTIME_FORK_AFTER_MAKE_SEND\\n\") - 1);"),
    ("\t(void)os_assumes_zero(launchd_set_bport(bsport));\n\t(void)os_assumes_zero(launchd_mport_deallocate(bsport));", "\t(void)os_assumes_zero(launchd_set_bport(bsport));\n\twrite(2, \"WINTOSH_RUNTIME_FORK_AFTER_SET_BPORT\\n\", sizeof(\"WINTOSH_RUNTIME_FORK_AFTER_SET_BPORT\\n\") - 1);\n\t(void)os_assumes_zero(launchd_mport_deallocate(bsport));\n\twrite(2, \"WINTOSH_RUNTIME_FORK_AFTER_DEALLOCATE\\n\", sizeof(\"WINTOSH_RUNTIME_FORK_AFTER_DEALLOCATE\\n\") - 1);"),
    ("\t(void)posix_assumes_zero(sigprocmask(SIG_BLOCK, &sigign_set, &oset));", "\t(void)posix_assumes_zero(sigprocmask(SIG_BLOCK, &sigign_set, &oset));\n\twrite(2, \"WINTOSH_RUNTIME_FORK_AFTER_SIGPROCMASK_BLOCK\\n\", sizeof(\"WINTOSH_RUNTIME_FORK_AFTER_SIGPROCMASK_BLOCK\\n\") - 1);"),
    ("\tr = fork();\n\tsaved_errno = errno;", "\twrite(2, \"WINTOSH_RUNTIME_FORK_BEFORE_FORK\\n\", sizeof(\"WINTOSH_RUNTIME_FORK_BEFORE_FORK\\n\") - 1);\n\tr = fork();\n\twrite(2, \"WINTOSH_RUNTIME_FORK_AFTER_FORK\\n\", sizeof(\"WINTOSH_RUNTIME_FORK_AFTER_FORK\\n\") - 1);\n\tsaved_errno = errno;"),
]
for old, new in replacements:
    if source.count(old) != 1:
        raise SystemExit(f"expected exactly one runtime_fork anchor: {old.splitlines()[0]}")
    source = source.replace(old, new, 1)

source = source.replace('#include "config.h"', '#include "config.h"\n/* WINTOSH_RUNTIME_FORK_TRACE */', 1)
path.write_text(source, encoding="utf-8", newline="")
print(f"DARLING_RUNTIME_FORK_TRACE_PATCHED={path}")
