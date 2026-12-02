#!/usr/bin/env python3
"""Add stderr markers around Darling launchd's system bootstrapper lifecycle."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-launchd-bootstrap-trace.py <Darling-source>")

path = Path(sys.argv[1]) / "src" / "launchd" / "src" / "core.c"
source = path.read_text(encoding="utf-8")
if "WINTOSH_LAUNCHD_BOOTSTRAP_TRACE" in source:
    print(f"DARLING_LAUNCHD_BOOTSTRAP_TRACE_ALREADY_PRESENT={path}")
    raise SystemExit(0)

source = source.replace(
    "\tbootstrapper = job_new(jm, thelabel, NULL, bootstrap_tool);",
    "\tbootstrapper = job_new(jm, thelabel, NULL, bootstrap_tool);\n"
    "\tif (bootstrapper) write(2, \"WINTOSH_LAUNCHD_BOOTSTRAPPER_CREATED\\n\", sizeof(\"WINTOSH_LAUNCHD_BOOTSTRAPPER_CREATED\\n\") - 1);",
    1,
)

dispatch_anchor = "\t\t(void)jobmgr_assumes(jmr, job_dispatch(bootstrapper, true) != NULL);"
dispatch_replacement = '''		if (bootstrapper->is_bootstrapper) write(2, "WINTOSH_LAUNCHD_BOOTSTRAP_DISPATCH_ENTER\\n", sizeof("WINTOSH_LAUNCHD_BOOTSTRAP_DISPATCH_ENTER\\n") - 1);
		job_t wintoshBootstrapDispatchResult = job_dispatch(bootstrapper, true);
		if (bootstrapper->is_bootstrapper) write(2, wintoshBootstrapDispatchResult ? "WINTOSH_LAUNCHD_BOOTSTRAP_DISPATCH_OK\\n" : "WINTOSH_LAUNCHD_BOOTSTRAP_DISPATCH_NULL\\n", wintoshBootstrapDispatchResult ? sizeof("WINTOSH_LAUNCHD_BOOTSTRAP_DISPATCH_OK\\n") - 1 : sizeof("WINTOSH_LAUNCHD_BOOTSTRAP_DISPATCH_NULL\\n") - 1);
		(void)jobmgr_assumes(jmr, wintoshBootstrapDispatchResult != NULL);'''
if dispatch_anchor not in source:
    raise SystemExit("launchd bootstrap dispatch anchor not found")
source = source.replace(dispatch_anchor, dispatch_replacement, 1)

start_entry = "job_start(job_t j)\n{\n\tuint64_t td;"
start_entry_replacement = "job_start(job_t j)\n{\n\tif (j->is_bootstrapper) write(2, \"WINTOSH_LAUNCHD_BOOTSTRAP_START_ENTER\\n\", sizeof(\"WINTOSH_LAUNCHD_BOOTSTRAP_START_ENTER\\n\") - 1);\n\tuint64_t td;"
if start_entry not in source:
    raise SystemExit("launchd job_start entry anchor not found")
source = source.replace(start_entry, start_entry_replacement, 1)

fork_anchor = "\tswitch (c = runtime_fork(j->weird_bootstrap ? j->j_port : j->mgr->jm_port)) {"
fork_replacement = "\tif (j->is_bootstrapper) write(2, \"WINTOSH_LAUNCHD_BOOTSTRAP_FORK_ENTER\\n\", sizeof(\"WINTOSH_LAUNCHD_BOOTSTRAP_FORK_ENTER\\n\") - 1);\n" + fork_anchor
if fork_anchor not in source:
    raise SystemExit("launchd runtime_fork anchor not found")
source = source.replace(fork_anchor, fork_replacement, 1)

source = source.replace(
    "\tcase -1:\n\t\tjob_log_error(j, LOG_ERR, \"fork() failed, will try again in one second\");",
    "\tcase -1:\n\t\tif (j->is_bootstrapper) write(2, \"WINTOSH_LAUNCHD_BOOTSTRAP_FORK_FAILED\\n\", sizeof(\"WINTOSH_LAUNCHD_BOOTSTRAP_FORK_FAILED\\n\") - 1);\n\t\tjob_log_error(j, LOG_ERR, \"fork() failed, will try again in one second\");",
    1,
)
source = source.replace(
    "\tcase 0:\n\t\tif (unlikely(_vproc_post_fork_ping())) {",
    "\tcase 0:\n\t\tif (j->is_bootstrapper) write(2, \"WINTOSH_LAUNCHD_BOOTSTRAP_CHILD\\n\", sizeof(\"WINTOSH_LAUNCHD_BOOTSTRAP_CHILD\\n\") - 1);\n\t\tif (unlikely(_vproc_post_fork_ping())) {",
    1,
)
source = source.replace(
    "\t\tread(_fd(execspair[1]), &c, sizeof(c));\n\n\t\tif (sipc) {",
    "\t\tread(_fd(execspair[1]), &c, sizeof(c));\n\t\tif (j->is_bootstrapper) write(2, \"WINTOSH_LAUNCHD_BOOTSTRAP_CHILD_RELEASED\\n\", sizeof(\"WINTOSH_LAUNCHD_BOOTSTRAP_CHILD_RELEASED\\n\") - 1);\n\n\t\tif (sipc) {",
    1,
)
source = source.replace(
    "\t\tjob_start_child(j);\n\t\tbreak;",
    "\t\tif (j->is_bootstrapper) write(2, \"WINTOSH_LAUNCHD_BOOTSTRAP_EXEC_ENTER\\n\", sizeof(\"WINTOSH_LAUNCHD_BOOTSTRAP_EXEC_ENTER\\n\") - 1);\n\t\tjob_start_child(j);\n\t\tbreak;",
    1,
)
source = source.replace(
    "\tdefault:\n\t\tj->start_time = runtime_get_opaque_time();\n\n\t\tjob_log(j, LOG_DEBUG, \"Started as PID: %u\", c);",
    "\tdefault:\n\t\tif (j->is_bootstrapper) write(2, \"WINTOSH_LAUNCHD_BOOTSTRAP_PARENT_FORKED\\n\", sizeof(\"WINTOSH_LAUNCHD_BOOTSTRAP_PARENT_FORKED\\n\") - 1);\n\t\tj->start_time = runtime_get_opaque_time();\n\n\t\tjob_log(j, LOG_DEBUG, \"Started as PID: %u\", c);",
    1,
)
source = source.replace(
    "\t\tif (kevent_mod(c, EVFILT_PROC, EV_ADD, proc_fflags, 0, root_jobmgr ? root_jobmgr : j->mgr) != -1) {\n\t\t\tjob_ignore(j);",
    "\t\tif (kevent_mod(c, EVFILT_PROC, EV_ADD, proc_fflags, 0, root_jobmgr ? root_jobmgr : j->mgr) != -1) {\n\t\t\tif (j->is_bootstrapper) write(2, \"WINTOSH_LAUNCHD_BOOTSTRAP_PROC_WATCHED\\n\", sizeof(\"WINTOSH_LAUNCHD_BOOTSTRAP_PROC_WATCHED\\n\") - 1);\n\t\t\tjob_ignore(j);",
    1,
)

if "WINTOSH_LAUNCHD_BOOTSTRAP_EXEC_ENTER" not in source or "WINTOSH_LAUNCHD_BOOTSTRAP_PROC_WATCHED" not in source:
    raise SystemExit("launchd bootstrap trace patch did not apply completely")
source = source.replace("#include \"config.h\"", "#include \"config.h\"\n/* WINTOSH_LAUNCHD_BOOTSTRAP_TRACE */", 1)
path.write_text(source, encoding="utf-8", newline="")
print(f"DARLING_LAUNCHD_BOOTSTRAP_TRACE_PATCHED={path}")
