#!/usr/bin/env python3
"""Mark each root kevent registration in launchd's jobmgr_new."""

from pathlib import Path
import argparse


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="Darling source root")
    args = parser.parse_args()
    path = args.source / "src/launchd/src/core.c"
    text = path.read_text()
    calls = [
        "kevent_mod(SIGTERM, EVFILT_SIGNAL, EV_ADD, 0, 0, jmr)",
        "kevent_mod(SIGUSR1, EVFILT_SIGNAL, EV_ADD, 0, 0, jmr)",
        "kevent_mod(SIGUSR2, EVFILT_SIGNAL, EV_ADD, 0, 0, jmr)",
        "kevent_mod(SIGINFO, EVFILT_SIGNAL, EV_ADD, 0, 0, jmr)",
        "kevent_mod((uintptr_t)&orphan_reap_timer, EVFILT_TIMER, EV_ADD, NOTE_SECONDS, 5, jmr)",
        "kevent_mod(0, EVFILT_FS, EV_ADD, VQ_MOUNT|VQ_UNMOUNT|VQ_UPDATE, 0, jmr)",
    ]
    for index, call in enumerate(calls, 1):
        old = f"(void)jobmgr_assumes_zero_p(jmr, {call});"
        new = (
            f'write(2, "WINTOSH_ROOT_KEVENT_{index}_BEFORE\\n", '
            f'sizeof("WINTOSH_ROOT_KEVENT_{index}_BEFORE\\n") - 1);\n\t\t'
            + old
            + f'\n\t\twrite(2, "WINTOSH_ROOT_KEVENT_{index}_AFTER\\n", '
            f'sizeof("WINTOSH_ROOT_KEVENT_{index}_AFTER\\n") - 1);'
        )
        if text.count(old) != 1:
            raise SystemExit(f"expected exactly one root event call #{index}")
        text = text.replace(old, new)
    path.write_text(text)
    print(f"instrumented {path}")


if __name__ == "__main__":
    main()
