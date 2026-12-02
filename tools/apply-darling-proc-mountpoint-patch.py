#!/usr/bin/env python3
"""Ensure DarlingServer's PID-namespace prefix has a proc mountpoint."""

import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-proc-mountpoint-patch.py <DarlingServer-source>")

path = Path(sys.argv[1]) / "src/darlingserver.cpp"
source = path.read_text(encoding="utf-8")
marker = "WINTOSH_PROC_MOUNTPOINT_ENSURE"
if marker in source:
    print(f"DARLINGSERVER_PROC_MOUNTPOINT_PATCH_ALREADY_PRESENT={path}")
    raise SystemExit(0)

anchor = '''			int procFd = openat(mergedFd, "proc", O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
			if (procFd < 0 || mount("proc", procFdPath(procFd).c_str(), "proc", 0, "") != 0)'''
replacement = '''			// WINTOSH_PROC_MOUNTPOINT_ENSURE: archive-backed rootfs layers may omit empty directories.
			if (mkdirat(mergedFd, "proc", 0555) != 0 && errno != EEXIST) {
				fprintf(stderr, "Cannot create procfs mountpoint: %s\\n", strerror(errno));
				exit(1);
			}
			int procFd = openat(mergedFd, "proc", O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
			if (procFd < 0 || mount("proc", procFdPath(procFd).c_str(), "proc", 0, "") != 0)'''
if source.count(anchor) != 1:
    raise SystemExit("DarlingServer procfs mount anchor not found exactly once")
path.write_text(source.replace(anchor, replacement, 1), encoding="utf-8", newline="")
print(f"DARLINGSERVER_PROC_MOUNTPOINT_PATCHED={path}")
