#!/usr/bin/env python3
"""Instrument launchd's job manager setup for a disposable Darling probe."""

from pathlib import Path
import argparse


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="Darling source root")
    args = parser.parse_args()
    path = args.source / "src/launchd/src/core.c"
    text = path.read_text()
    edits = [
        ("jobmgr_init(bool sflag)\n{", "jobmgr_init(bool sflag)\n{\n\twrite(2, \"WINTOSH_JOBMGR_INIT_ENTER\\n\", sizeof(\"WINTOSH_JOBMGR_INIT_ENTER\\n\") - 1);"),
        ("\tos_assert((root_jobmgr = jobmgr_new(NULL, MACH_PORT_NULL, MACH_PORT_NULL, sflag, root_session_type, false, MACH_PORT_NULL)) != NULL);", "\twrite(2, \"WINTOSH_JOBMGR_BEFORE_ROOT_NEW\\n\", sizeof(\"WINTOSH_JOBMGR_BEFORE_ROOT_NEW\\n\") - 1);\n\tos_assert((root_jobmgr = jobmgr_new(NULL, MACH_PORT_NULL, MACH_PORT_NULL, sflag, root_session_type, false, MACH_PORT_NULL)) != NULL);\n\twrite(2, \"WINTOSH_JOBMGR_AFTER_ROOT_NEW\\n\", sizeof(\"WINTOSH_JOBMGR_AFTER_ROOT_NEW\\n\") - 1);"),
        ("\tos_assert((_s_xpc_system_domain = jobmgr_new_xpc_singleton_domain(root_jobmgr, \"com.apple.xpc.system\")) != NULL);", "\twrite(2, \"WINTOSH_JOBMGR_BEFORE_XPC_DOMAIN\\n\", sizeof(\"WINTOSH_JOBMGR_BEFORE_XPC_DOMAIN\\n\") - 1);\n\tos_assert((_s_xpc_system_domain = jobmgr_new_xpc_singleton_domain(root_jobmgr, \"com.apple.xpc.system\")) != NULL);\n\twrite(2, \"WINTOSH_JOBMGR_AFTER_XPC_DOMAIN\\n\", sizeof(\"WINTOSH_JOBMGR_AFTER_XPC_DOMAIN\\n\") - 1);"),
        ("\ts_no_hang_fd = open(\"/dev/autofs_nowait\", O_EVTONLY | O_NONBLOCK);", "\twrite(2, \"WINTOSH_JOBMGR_BEFORE_AUTOFS_OPEN\\n\", sizeof(\"WINTOSH_JOBMGR_BEFORE_AUTOFS_OPEN\\n\") - 1);\n\ts_no_hang_fd = open(\"/dev/autofs_nowait\", O_EVTONLY | O_NONBLOCK);\n\twrite(2, \"WINTOSH_JOBMGR_AFTER_AUTOFS_OPEN\\n\", sizeof(\"WINTOSH_JOBMGR_AFTER_AUTOFS_OPEN\\n\") - 1);"),
        ("\t\tif (jobmgr_assumes_zero_p(root_jobmgr, (s_no_hang_fd = open(\"/dev\", O_EVTONLY | O_NONBLOCK))) != -1) {", "\t\twrite(2, \"WINTOSH_JOBMGR_BEFORE_DEV_OPEN\\n\", sizeof(\"WINTOSH_JOBMGR_BEFORE_DEV_OPEN\\n\") - 1);\n\t\tif (jobmgr_assumes_zero_p(root_jobmgr, (s_no_hang_fd = open(\"/dev\", O_EVTONLY | O_NONBLOCK))) != -1) {\n\t\t\twrite(2, \"WINTOSH_JOBMGR_AFTER_DEV_OPEN\\n\", sizeof(\"WINTOSH_JOBMGR_AFTER_DEV_OPEN\\n\") - 1);"),
        ("\t\t\t(void)jobmgr_assumes_zero_p(root_jobmgr, kevent_mod((uintptr_t)s_no_hang_fd, EVFILT_VNODE, EV_ADD, fflags, 0, root_jobmgr));", "\t\t\twrite(2, \"WINTOSH_JOBMGR_BEFORE_KEVENT_MOD\\n\", sizeof(\"WINTOSH_JOBMGR_BEFORE_KEVENT_MOD\\n\") - 1);\n\t\t\t(void)jobmgr_assumes_zero_p(root_jobmgr, kevent_mod((uintptr_t)s_no_hang_fd, EVFILT_VNODE, EV_ADD, fflags, 0, root_jobmgr));\n\t\t\twrite(2, \"WINTOSH_JOBMGR_AFTER_KEVENT_MOD\\n\", sizeof(\"WINTOSH_JOBMGR_AFTER_KEVENT_MOD\\n\") - 1);"),
        ("\ts_no_hang_fd = _fd(s_no_hang_fd);", "\ts_no_hang_fd = _fd(s_no_hang_fd);\n\twrite(2, \"WINTOSH_JOBMGR_INIT_RETURN\\n\", sizeof(\"WINTOSH_JOBMGR_INIT_RETURN\\n\") - 1);"),
    ]
    for old, new in edits:
        if text.count(old) != 1:
            raise SystemExit(f"expected exactly one match: {old.splitlines()[0]}")
        text = text.replace(old, new)
    path.write_text(text)
    print(f"instrumented {path}")


if __name__ == "__main__":
    main()
