#!/usr/bin/env python3
"""Instrument jobmgr_new's Mach-port and event registration steps."""

from pathlib import Path
import argparse


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="Darling source root")
    args = parser.parse_args()
    path = args.source / "src/launchd/src/core.c"
    text = path.read_text()
    edits = [
        ("jobmgr_new(jobmgr_t jm, mach_port_t requestorport, mach_port_t transfer_port, bool sflag, const char *name, bool skip_init, mach_port_t asport)\n{", "jobmgr_new(jobmgr_t jm, mach_port_t requestorport, mach_port_t transfer_port, bool sflag, const char *name, bool skip_init, mach_port_t asport)\n{\n\twrite(2, \"WINTOSH_JOBMGR_NEW_ENTER\\n\", sizeof(\"WINTOSH_JOBMGR_NEW_ENTER\\n\") - 1);"),
        ("\t} else if (jobmgr_assumes_zero(jmr, launchd_mport_create_recv(&jmr->jm_port)) != KERN_SUCCESS) {", "\t} else {\n\t\twrite(2, \"WINTOSH_JOBMGR_BEFORE_PORT_CREATE_RECV\\n\", sizeof(\"WINTOSH_JOBMGR_BEFORE_PORT_CREATE_RECV\\n\") - 1);\n\t\tif (jobmgr_assumes_zero(jmr, launchd_mport_create_recv(&jmr->jm_port)) != KERN_SUCCESS) {\n\t\t\twrite(2, \"WINTOSH_JOBMGR_PORT_CREATE_RECV_FAILED\\n\", sizeof(\"WINTOSH_JOBMGR_PORT_CREATE_RECV_FAILED\\n\") - 1);"),
        ("\t\tgoto out_bad;\n\t}\n\n\tif (!name) {", "\t\t\tgoto out_bad;\n\t\t}\n\t\twrite(2, \"WINTOSH_JOBMGR_AFTER_PORT_CREATE_RECV\\n\", sizeof(\"WINTOSH_JOBMGR_AFTER_PORT_CREATE_RECV\\n\") - 1);\n\t}\n\n\tif (!name) {"),
        ("\tif (!jm) {\n\t\t(void)jobmgr_assumes_zero_p(jmr, kevent_mod(SIGTERM", "\tif (!jm) {\n\t\twrite(2, \"WINTOSH_JOBMGR_BEFORE_ROOT_KEVENTS\\n\", sizeof(\"WINTOSH_JOBMGR_BEFORE_ROOT_KEVENTS\\n\") - 1);\n\t\t(void)jobmgr_assumes_zero_p(jmr, kevent_mod(SIGTERM"),
        ("\t\t(void)jobmgr_assumes_zero_p(jmr, kevent_mod(0, EVFILT_FS, EV_ADD, VQ_MOUNT|VQ_UNMOUNT|VQ_UPDATE, 0, jmr));\n\t}", "\t\t(void)jobmgr_assumes_zero_p(jmr, kevent_mod(0, EVFILT_FS, EV_ADD, VQ_MOUNT|VQ_UNMOUNT|VQ_UPDATE, 0, jmr));\n\t\twrite(2, \"WINTOSH_JOBMGR_AFTER_ROOT_KEVENTS\\n\", sizeof(\"WINTOSH_JOBMGR_AFTER_ROOT_KEVENTS\\n\") - 1);\n\t}"),
        ("\tif (!bootstrapper || !bootstrapper->weird_bootstrap) {\n\t\tif (jobmgr_assumes_zero(jmr, runtime_add_mport", "\tif (!bootstrapper || !bootstrapper->weird_bootstrap) {\n\t\twrite(2, \"WINTOSH_JOBMGR_BEFORE_ADD_MPORT\\n\", sizeof(\"WINTOSH_JOBMGR_BEFORE_ADD_MPORT\\n\") - 1);\n\t\tif (jobmgr_assumes_zero(jmr, runtime_add_mport"),
        ("\t\t\tgoto out_bad;\n\t\t}\n\t}\n\n\tjobmgr_log(jmr, LOG_DEBUG, \"Created job manager", "\t\t\tgoto out_bad;\n\t\t}\n\t\twrite(2, \"WINTOSH_JOBMGR_AFTER_ADD_MPORT\\n\", sizeof(\"WINTOSH_JOBMGR_AFTER_ADD_MPORT\\n\") - 1);\n\t}\n\n\tjobmgr_log(jmr, LOG_DEBUG, \"Created job manager"),
    ]
    for old, new in edits:
        if text.count(old) != 1:
            raise SystemExit(f"expected exactly one match: {old.splitlines()[0]}")
        text = text.replace(old, new)
    path.write_text(text)
    print(f"instrumented {path}")


if __name__ == "__main__":
    main()
