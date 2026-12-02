#!/usr/bin/env bash
# Run Darwin_Computa's normal darlingserver -> launchd bootstrap without
# DSERVER_INIT or syscall/RPC tracing, then retain the bounded startup log.
set -uo pipefail

if [[ $# -lt 1 || $# -gt 8 ]]; then
    echo "usage: $0 <darwin-computa-root> [duration-seconds] [--dump-exec-arguments] [--trace-syscalls] [--trace-syscall-results=<pid>] [--trace-darwin-rpc] [--dump-darwin-rpc] [--trace-dyld] [--trace-epoll] [--trace-datagrams] [--trace-poll] [--enable-launchd-debug]" >&2
    exit 64
fi

COMPUTA_ROOT=${1%/}
DURATION=${2:-90}
EXEC_DUMP=0
TRACE_SYSCALLS=0
TRACE_RESULTS_PID=-1
LAUNCHD_DEBUG=0
TRACE_DARWIN_RPC=0
DUMP_DARWIN_RPC=0
TRACE_DYLD=0
TRACE_EPOLL=0
TRACE_DGRAM=0
TRACE_POLL=0
if [[ ! "$DURATION" =~ ^[0-9]+$ ]] || (( DURATION < 10 || DURATION > 600 )); then
    echo "duration must be an integer from 10 through 600 seconds" >&2
    exit 64
fi
for option in "${@:3}"; do
    case "$option" in
        --dump-exec-arguments) EXEC_DUMP=1 ;;
        --trace-syscalls) TRACE_SYSCALLS=1 ;;
        --trace-syscall-results=*) TRACE_RESULTS_PID=${option#*=} ;;
        --trace-darwin-rpc) TRACE_DARWIN_RPC=1 ;;
        --dump-darwin-rpc) DUMP_DARWIN_RPC=1 ;;
        --trace-dyld) TRACE_DYLD=1 ;;
        --trace-epoll) TRACE_EPOLL=1 ;;
        --trace-datagrams) TRACE_DGRAM=1 ;;
        --trace-poll) TRACE_POLL=1 ;;
        --enable-launchd-debug) LAUNCHD_DEBUG=1 ;;
        *) echo "unknown probe option: $option" >&2; exit 64 ;;
    esac
done
if [[ ! "$TRACE_RESULTS_PID" =~ ^-?[0-9]+$ ]]; then
    echo "trace PID must be an integer" >&2
    exit 64
fi

RUNTIME="$COMPUTA_ROOT/project/linux/Build/Release/boxedwine"
if [[ ! -x "$RUNTIME" ]]; then
    echo "Darwin_Computa runtime is missing or not executable: $RUNTIME" >&2
    exit 66
fi

LOG=$(mktemp "/tmp/wintosh-launchd-probe.XXXXXX") || exit 73
RUNTIME_PID=

runtime_alive() {
    [[ -n "$RUNTIME_PID" ]] || return 1
    kill -0 "$RUNTIME_PID" 2>/dev/null || return 1
    local state
    state=$(ps -o stat= -p "$RUNTIME_PID" 2>/dev/null | tr -d '[:space:]')
    [[ -n "$state" && "$state" != Z* ]]
}

stop_runtime() {
    [[ -n "$RUNTIME_PID" ]] || return 0
    if runtime_alive; then
        kill -TERM "$RUNTIME_PID" 2>/dev/null || true
        for _ in {1..30}; do
            runtime_alive || break
            sleep 0.1
        done
        if runtime_alive; then
            kill -KILL "$RUNTIME_PID" 2>/dev/null || true
        fi
    fi
    wait "$RUNTIME_PID" 2>/dev/null || true
    RUNTIME_PID=
}
trap stop_runtime EXIT
trap 'stop_runtime; exit 130' INT
trap 'stop_runtime; exit 143' TERM

# Keep the default run untraced. Optional switches are deliberately explicit:
# argv logging identifies process starts; syscall tracing is timing-sensitive.
TRACE_ENV=()
[[ $EXEC_DUMP == 1 ]] && TRACE_ENV+=(BW64_EXECDUMP=1)
[[ $TRACE_SYSCALLS == 1 ]] && TRACE_ENV+=(BW64_SYSTRACE=1)
[[ $TRACE_DARWIN_RPC == 1 ]] && TRACE_ENV+=(BW64_RPCSEND=1)
[[ $DUMP_DARWIN_RPC == 1 ]] && TRACE_ENV+=(BW64_RPCDUMP=1)
[[ $TRACE_DYLD == 1 ]] && TRACE_ENV+=(BW64_DYLDLOG=1)
[[ $TRACE_EPOLL == 1 ]] && TRACE_ENV+=(BW64_EPDUMP=1)
[[ $TRACE_DGRAM == 1 ]] && TRACE_ENV+=(BW64_DGRAM=1)
[[ $TRACE_POLL == 1 ]] && TRACE_ENV+=(BW64_POLLDUMP=1)
if (( TRACE_RESULTS_PID >= 0 )); then
    TRACE_ENV+=(BW64_TRACEPID="$TRACE_RESULTS_PID" BW64_SYSTRACE_RET=1)
fi
if [[ $LAUNCHD_DEBUG == 1 ]]; then
    DEBUG_OVERLAY_DIR=$(mktemp -d "/tmp/wintosh-launchd-debug-overlay.XXXXXX") || exit 73
    # Keep any caller-provided Darling overlay (e.g. a diagnostic server/libSystem
    # pair) when adding the launchd debug flag. FsZip has one overlay path, so
    # merge both archives into a temporary directory and rebuild one archive.
    if [[ -n ${WINTOSH_DARWIN_EXTRA_ZIP:-} ]]; then
        if [[ ! -f "$WINTOSH_DARWIN_EXTRA_ZIP" ]] || ! command -v unzip >/dev/null 2>&1; then
            echo "cannot combine launchd debug overlay with WINTOSH_DARWIN_EXTRA_ZIP" >&2
            exit 66
        fi
        unzip -oq "$WINTOSH_DARWIN_EXTRA_ZIP" -d "$DEBUG_OVERLAY_DIR" || exit 66
    fi
    mkdir -p "$DEBUG_OVERLAY_DIR/usr/libexec/darling/private/var/db"
    : > "$DEBUG_OVERLAY_DIR/usr/libexec/darling/private/var/db/.launchd_log_debug"
    DEBUG_OVERLAY_ZIP="$DEBUG_OVERLAY_DIR/launchd-debug-overlay.zip"
    (cd "$DEBUG_OVERLAY_DIR" && zip -q -r "$DEBUG_OVERLAY_ZIP" usr) || exit 73
    if [[ -d "$DEBUG_OVERLAY_DIR/lib" ]]; then
        (cd "$DEBUG_OVERLAY_DIR" && zip -q -r "$DEBUG_OVERLAY_ZIP" lib) || exit 73
    fi
    TRACE_ENV+=(WINTOSH_DARWIN_EXTRA_ZIP="$DEBUG_OVERLAY_ZIP")
    echo "WINTOSH_LAUNCHD_DEBUG_OVERLAY=$DEBUG_OVERLAY_ZIP"
fi
env -u DSERVER_INIT -u DSERVER_INIT_ARGV \
    -u BW64_SYSTRACE -u BW64_DEVMACHTRACE -u BW64_RPCSEND \
    -u BW64_RPCDUMP -u BW64_IPCDUMP -u BW64_DGRAM \
    -u BW64_EPDUMP -u BW64_POLLDUMP -u BW64_KQCHAN_COMPAT -u BW64_EXECDUMP -u BW64_DYLDLOG \
    "${TRACE_ENV[@]}" "$RUNTIME" --darwin-run /usr/bin/darlingserver >"$LOG" 2>&1 &
RUNTIME_PID=$!

for ((elapsed = 0; elapsed < DURATION; elapsed++)); do
    if ! runtime_alive; then
        RUNTIME_STATE=EXITED
        break
    fi
    sleep 1
done
if [[ -z ${RUNTIME_STATE:-} ]]; then
    if runtime_alive; then
        RUNTIME_STATE=TIMED_OUT
    else
        RUNTIME_STATE=EXITED
    fi
fi
stop_runtime

echo "WINTOSH_LAUNCHD_PROBE_RUNTIME=$RUNTIME_STATE"
echo "WINTOSH_LAUNCHD_PROBE_LOG=$LOG"
echo "--- guest exec/exit records ---"
grep -aE 'sys_execve64:|CPU64: exit_group syscall' "$LOG" || true
echo "--- launchd / service markers ---"
grep -aiE 'launchd_runtime_init|jobmgr_init|launchctl|shellspawn|job_dispatch|abort|exception' "$LOG" || true
echo "--- full log retained at $LOG ---"
