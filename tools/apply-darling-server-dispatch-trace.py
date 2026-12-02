#!/usr/bin/env python3
"""Add RPC begin/end and pthread-cancellation logging to a disposable server checkout.

Pass a disposable DarlingServer source tree. Runtime logging is enabled only
in the disposable server binary to which the patch is applied. Use only a
temporary overlay for a diagnostic run; do not install this binary globally.
"""

from __future__ import annotations

import argparse
from pathlib import Path


THREAD_OLD = "\tself->_currentContinuation = nullptr;\n\tself->makePendingCallActive();\n\tself->_activeCall->processCall();"
THREAD_NEW = '''\tself->_currentContinuation = nullptr;
\tself->makePendingCallActive();

\tauto activeCall = self->_activeCall;
\tconst auto callNumber = activeCall->number();
\tconst char* callName = DarlingServer::Call::callNumberToString(callNumber);
\tmicrothreadLog.error() << "WINTOSH_RPC_BEGIN id=" << static_cast<unsigned int>(callNumber)
\t\t<< " call=" << callName << microthreadLog.endLog;

\tactiveCall->processCall();

\tmicrothreadLog.error() << "WINTOSH_RPC_END id=" << static_cast<unsigned int>(callNumber)
\t\t<< " call=" << callName << microthreadLog.endLog;'''

CANCEL_OLD = "void DarlingServer::Call::PthreadCanceled::processCall() {\n\tint code = 0;"
CANCEL_NEW = '''void DarlingServer::Call::PthreadCanceled::processCall() {
\tcallLog.error() << "WINTOSH_RPC_BODY call=pthread_canceled action=" << _body.action << callLog.endLog;
\tint code = 0;'''


def replace_once(path: Path, old: str, new: str, marker: str) -> None:
    text = path.read_text(encoding="utf-8")
    if marker in text:
        if path.name == "thread.cpp":
            text = text.replace(
                '\tfprintf(stderr, "WINTOSH_RPC_BEGIN id=%u call=%s\\n", static_cast<unsigned int>(callNumber), callName);',
                '\tmicrothreadLog.error() << "WINTOSH_RPC_BEGIN id=" << static_cast<unsigned int>(callNumber)\n'
                '\t\t<< " call=" << callName << microthreadLog.endLog;',
            ).replace(
                '\tfprintf(stderr, "WINTOSH_RPC_END id=%u call=%s\\n", static_cast<unsigned int>(callNumber), callName);',
                '\tmicrothreadLog.error() << "WINTOSH_RPC_END id=" << static_cast<unsigned int>(callNumber)\n'
                '\t\t<< " call=" << callName << microthreadLog.endLog;',
            ).replace(
                '\tmicrothreadLog.warning() << "WINTOSH_RPC_BEGIN pid=" << (self->_process ? self->_process->id() : -1)\n'
                '\t\t<< " tid=" << self->_tid << " nsid=" << self->_nstid << " id=" << static_cast<unsigned int>(callNumber)\n'
                '\t\t<< " call=" << callName << microthreadLog.endLog;',
                '\tmicrothreadLog.error() << "WINTOSH_RPC_BEGIN id=" << static_cast<unsigned int>(callNumber)\n'
                '\t\t<< " call=" << callName << microthreadLog.endLog;',
            ).replace(
                '\tmicrothreadLog.warning() << "WINTOSH_RPC_END pid=" << (self->_process ? self->_process->id() : -1)\n'
                '\t\t<< " tid=" << self->_tid << " nsid=" << self->_nstid << " id=" << static_cast<unsigned int>(callNumber)\n'
                '\t\t<< " call=" << callName << microthreadLog.endLog;',
                '\tmicrothreadLog.error() << "WINTOSH_RPC_END id=" << static_cast<unsigned int>(callNumber)\n'
                '\t\t<< " call=" << callName << microthreadLog.endLog;',
            )
        else:
            text = text.replace(
                '\tfprintf(stderr, "WINTOSH_RPC_BODY call=pthread_canceled action=%u\\n", static_cast<unsigned int>(_body.action));',
                '\tcallLog.error() << "WINTOSH_RPC_BODY call=pthread_canceled action=" << _body.action << callLog.endLog;',
            ).replace(
                '\tcallLog.warning() << "WINTOSH_RPC_BODY pid=" << _header.pid << " tid=" << _header.tid\n'
                '\t\t<< " call=pthread_canceled action=" << _body.action << callLog.endLog;',
                '\tcallLog.error() << "WINTOSH_RPC_BODY call=pthread_canceled action=" << _body.action << callLog.endLog;',
            )
        path.write_text(text, encoding="utf-8", newline="")
        return
    if old not in text:
        raise SystemExit(f"Expected instrumentation anchor not found in {path}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("darlingserver_source", type=Path)
    source = parser.parse_args().darlingserver_source.resolve()

    thread_cpp = source / "src/thread.cpp"
    call_cpp = source / "src/call.cpp"
    logging_cpp = source / "src/logging.cpp"
    for path in (thread_cpp, call_cpp, logging_cpp):
        if not path.is_file():
            raise SystemExit(f"Not a DarlingServer source tree: missing {path}")

    replace_once(thread_cpp, THREAD_OLD, THREAD_NEW, "WINTOSH_RPC_BEGIN")
    replace_once(call_cpp, CANCEL_OLD, CANCEL_NEW, "WINTOSH_RPC_BODY")
    logging_text = logging_cpp.read_text(encoding="utf-8")
    if "WINTOSH_FORCE_SERVER_STDERR" not in logging_text:
        old = "return val && strlen(val) >= 1 && (val[0] == 't' || val[0] == 'T' || val[0] == '1');"
        if old not in logging_text:
            raise SystemExit(f"Expected stderr logging anchor not found in {logging_cpp}")
        logging_cpp.write_text(logging_text.replace(old, "return true; // WINTOSH_FORCE_SERVER_STDERR", 1), encoding="utf-8", newline="")
    print(f"DARLINGSERVER_RPC_TRACE_PATCHED={source}")


if __name__ == "__main__":
    main()
