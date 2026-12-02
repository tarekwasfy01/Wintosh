# WSL / emulated-Linux backend prototype

`tools/Invoke-DarlingWslBackend.ps1` connects the separate Darwin_Computa runtime to WintOS. It leaves the native Windows Mach-O adapter intact and can probe WSL, forward an ordinary Linux command, or start the Darling backend.

## Contract

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\Invoke-DarlingWslBackend.ps1 -Mode Probe
powershell -ExecutionPolicy Bypass -File .\tools\Invoke-DarlingWslBackend.ps1 -Mode Run -Distribution <name> -DarlingCommand <path> -DarlingArgument <args>
powershell -ExecutionPolicy Bypass -File .\tools\Build-DarwinComputaWslBackend.ps1 -Distribution <name> -ComputaRoot /opt/Darwin_Computa
powershell -ExecutionPolicy Bypass -File .\tools\Invoke-DarlingWslBackend.ps1 -Mode DarwinComputa -Distribution <name> -ComputaRoot /opt/Darwin_Computa -GuestMachO /usr/bin/sw_vers
powershell -ExecutionPolicy Bypass -File .\tools\Invoke-DarlingWslBackend.ps1 -Mode DarwinComputa -Distribution <name> -ComputaRoot /opt/Darwin_Computa -WindowsAppPath 'C:\Apps\Example.app' -GuestBundleExecutable Example
powershell -ExecutionPolicy Bypass -File .\tools\Invoke-DarlingWslBackend.ps1 -Mode LaunchdProbe -Distribution <name> -ComputaRoot /home/<user>/Darwin_Computa -ProbeDurationSeconds 90 -DumpExecArguments
# Add -TraceSyscalls only for a timing-sensitive diagnostic run.
# Add -EnableLaunchdDebug to route launchd's internal logs to its debug file.
# WSL2 is permitted only for development and compatibility tests:
powershell -ExecutionPolicy Bypass -File .\tools\Build-DarwinComputaWslBackend.ps1 -Distribution <name> -ComputaRoot /opt/Darwin_Computa -AllowWsl2ForDevelopment
powershell -ExecutionPolicy Bypass -File .\tools\Invoke-DarlingWslBackend.ps1 -Mode DarwinComputa -Distribution <name> -ComputaRoot /opt/Darwin_Computa -AllowWsl2ForDevelopment
# Run from an elevated PowerShell to enable WSL1 and convert Ubuntu:
powershell -ExecutionPolicy Bypass -File .\tools\Enable-DarlingWsl1.ps1 -Distribution Ubuntu -BackupPath D:\Backups\Ubuntu-before-WSL1.tar
```

The WSL1 preparation script must be run as Administrator. It enables the
Windows optional feature without forcing an immediate reboot; if Windows
requests a restart, restart and rerun the script. `-BackupPath` is optional;
when supplied, the script exports the distribution before conversion.

The build script checks the selected distribution version and build packages,
sets the x86-64 guest and Darwin defines, applies the WintOS syscall, clock,
timerfd and pidfd patches, updates Darling's rootfs ZIP builder to stage its
declared helper when that source tree is present, builds the Linux target, then
runs both upstream self-tests. Install these packages first:
`build-essential`, `libsdl2-dev`, `libssl-dev`, `libcurl4-openssl-dev`,
`libminizip-dev`, `libgl-dev` and `libglu1-mesa-dev`. GCC 15 may require a
downstream compatibility fix for a packed ELF field in `loader64.cpp`; the
script reports the compiler failure and does not patch the external checkout.

In `DarwinComputa` mode, `-ComputaRoot` points to the Darwin_Computa checkout inside WSL. The wrapper checks the selected distribution's WSL version and requires **WSL1** by default; WSL2 needs the explicit `-AllowWsl2ForDevelopment` switch. It calls `tools/run-darwin-computa-once.sh`, which invokes `project/linux/Build/Release/boxedwine --darwin-run /usr/bin/darlingserver` with `DSERVER_INIT=<GuestMachO>`. This is the project's direct-init demo path; it bypasses full `launchd` service bootstrap.

Additional arguments are encoded in PowerShell as concatenated UTF-8 records
`byte_length:hex_bytes` before crossing the WSL command-line boundary. The
`tools/Build-DarwinComputaWslBackend.ps1` applies the corresponding idempotent
startup patch to `source/sdl/main.cpp` before building. Darwin_Computa then
transports that ASCII string in its startup environment; a WintOS
`LD_PRELOAD` shim decodes it at Darling's `mldr` exec boundary. The optional
Darwin_Computa output patch in `tools/apply-darwin-output-record-patch.py`
changes guest `write(1/2)` logging into records of the form
`WINTOSH_GUEST_OUTPUT fd=… pid=… len=… hex=…`; the wrapper decoder restores
the exact bytes, including newlines and non-ASCII UTF-8. This source patch must
be applied to the WSL checkout before rebuilding. The clean build must use the
full Darwin x64 defines; changing defines without cleaning can leave stale
objects because the Makefile does not track compiler flags. The WintOS build
script supplies these defines. A clean build passed the x64 and Darwin
self-tests. The complete PowerShell → WSL1 → Boxedwine → Darling → Mach-O path
was verified with `/bin/echo` arguments `hello`, `a b`, an empty string, and
UTF-8 `ü`; output was `hello a b  ü` and guest exit status was 0. The shim
reserves the decoded string vector before storing short arguments, keeping
their inline buffers stable through the emulated `execve` call. This proves
argv and text output for this CLI case only; arbitrary binary streams and
stderr still need separate validation.

Before launch, the wrapper checks whether the requested system executable is a
symlink in `darling.zip` or in the staged writable overlay. If so, it copies the resolved Mach-O to the same path
in the writable rootfs overlay. This works around the current direct-init
symlink-to-executable failure while preserving the archive and original
Darling package. This also handles a bundle's `Contents/MacOS` executable
symlink when its target is another regular file in the staged bundle.

`Windows/WintOS -> wsl.exe -> WSL Linux process -> Boxedwine CPU + Linux kernel emulator -> Darling/darlingserver -> Mach-O`

With `-WindowsAppPath` and `-GuestBundleExecutable`, the PowerShell wrapper
copies a Windows `.app` directory into a unique temporary location inside the
Darling rootfs, checks the executable path, runs it, and removes the staged
copy afterward. It reads `CFBundleExecutable` from XML or binary `Contents/Info.plist`
with Python's `plistlib`; without a plist, it falls back to the bundle name.
`-GuestBundleExecutable` can override discovery. A fixture with a relative
`Contents/MacOS` symlink to a Mach-O under `Contents/Resources` was staged and
launched successfully. This validates that specific symlink and path flow; it
does not establish compatibility with arbitrary real app bundles.

Darwin_Computa's direct-init mode leaves the `darlingserver` process alive after
the guest command exits. `tools/run-darwin-computa-once.sh` supervises that
one-shot path, waits for the guest `mldr` exit record, returns its exit status,
and force-stops only the Boxedwine process it started. Guest stdout/stderr is
emitted without the emulator's log prefix through the structured output-record
patch described above. The PowerShell launcher returns the guest's exit code.
It also fails early if `mldr` exits before the requested
guest starts. This is a bounded one-command lifecycle, not a graceful service
shutdown, persistent service, or launchd replacement.

WSL1 is a Windows-provided Linux-to-Windows syscall compatibility layer, not a library embedded in WintOS. Boxedwine is an ordinary process that emulates the Linux kernel in userspace. WintOS can orchestrate these existing components, but cannot turn WSL1 itself into an in-process WintOS module. The Darwin_Computa checkout's MSVC project does not build its Darwin path, so this backend uses its Linux target inside WSL. A Windows `.app` still needs a staging bridge to the Darwin guest filesystem.

## WSL source and driver boundary

Microsoft publishes the WSL repository under MIT, including the command-line
tools, service, Linux-side init/daemons and Plan 9 file server. Microsoft still
identifies `Lxcore.sys` (the WSL1 kernel driver) as closed source; `P9rdr.sys`
and `p9np.dll` are also Windows-image components, not downloadable WSL source
packages. The public WSL repository therefore cannot supply a buildable WSL1
syscall layer for embedding in WintOS. On Windows, WSL1 must use the driver's
Windows optional feature; a separately downloaded driver is not an available
substitute. Sources: [Microsoft's WSL component and source status](https://learn.microsoft.com/en-us/windows/wsl/opensource), [microsoft/WSL repository and MIT license](https://github.com/microsoft/WSL).

## Full-Darling completion gates

1. **Complete:** Build Darwin_Computa's x86-64 Linux target inside the deployment WSL1 distribution with `BOXEDWINE_GUEST_X64=1` and `BOXEDWINE_DARWIN=1`; preserve the GPLv2 component boundary.
2. **Partial:** Stage the Darling rootfs and dependency closure; `mldr` has now run a real Mach-O CLI tool, but the full `launchd`/framework closure is not verified.
3. Boot normal `launchd` and complete its system-job bootstrap for `launchctl`, `shellspawn` and service processes.
4. **Partial:** Stage a Windows `.app` directory into the Darling rootfs, discover its executable, and materialize an executable symlink. CLI argv/text output is verified; validate resource/framework symlinks on real bundles and test binary streams and stderr.
5. Verify multiple apps, lifecycle and IPC, then Cocoa/AppKit windows and input/output through the SDL/graphics bridge.

Do not label this a full Darling runtime until those gates pass. Exit `20` means WSL is unavailable/access denied; exit `21` means the invocation failed. A successful WSL probe does not prove a Mach-O app runs.

## Launchd bootstrap frontier

The pinned Darwin_Computa checkout in `darling-computa-source/` explicitly
records that an **untraced** run passes `launchd_runtime_init`, prints its
startup banner, reaches `jobmgr_init`/`launchd_runtime`, and then idles in
`mach_msg`. Its README calls the earlier apparent deadlock a tracing artifact.
This supersedes the stack-based conclusion from the instrumented WSL run; the
RPC trace changes timing and cannot be treated as proof that call 31 is the
current blocker. The local checkout is pinned at
[`ff9b969`](https://github.com/andrewnakas/Darwin_Computa/blob/ff9b96934a2577e158a8c6f516534d6425fc8a69/README.md#L90-L100).

The documented next frontier is later in startup: `jobmgr_init` does not
successfully start `/bin/launchctl bootstrap -S System`, so no service process
such as `launchctl` or `shellspawn` appears. Darling's pinned launchd source
creates this bootstrap job and routes it through `job_dispatch`;
`job_start` then handles the exec socketpair and process creation. The later
WSL1 probe below narrows the current wait to a pending `mach_msg_overwrite`
receive after fixing a mixed RPC ABI mismatch. Keep the kqueue call-31 byte
captures as diagnostic evidence only; do not rewrite the request ABI from
those traces.

### Latest WSL1 compatibility probe (2026-12-01)

An isolated DarlingServer rebuild now matches incoming RPC payload sizes to
the generated current call structures before applying the older Darwin_Computa
call-number translation. This mixed-ABI guard is required because the WintOS
overlay supplies a rebuilt `libsystem_kernel.dylib` while the staged
Darwin_Computa userspace still uses its older RPC numbering. A 16-byte wire
call 39 is the current header-only `mach_reply_port`; an older 24-byte call 39
is translated to `mach_port_deallocate` (current call 42). The latter reached
the XNU trap and returned success, and the reply was sent.

The next 25-second traced launchd probe passed those RPCs and continued through
additional reply-port and thread setup. Its final request is a blocking
`mach_msg_overwrite` receive; no launchd service process or kqueue-entry marker
appears before timeout. This narrows the next investigation to why that
bootstrap message receive remains pending and whether its sender/service is
being started. The compatibility patch and rebuilt server are diagnostic
artifacts in the local workspace/WSL temporary directories; no GitHub files,
release, or Darling rootfs were modified.

A follow-up instrumented `mach_msg_overwrite_trap` around `ipc_kmsg_send` and
`ipc_mqueue_receive`. The server's send stage returns. An earlier combined
send/receive call also returns; a later one sends Mach message ID 200 to guest
port 1795, then waits on receive port 1027 without returning before timeout.
This makes the current frontier the missing peer or reply for that specific
Mach request. The temporary source instrumentation is reproducible with
`tools/apply-darling-machmsg-stage-trace.py`; its markers are filtered to the
observed 40-byte send, 320-byte receive, and receive port 1027.
`Invoke-DarlingWslBackend.ps1 -Mode LaunchdProbe` invokes
`tools/probe-darling-launchd.sh` to capture the clean, bounded startup first;
it deliberately removes `DSERVER_INIT` and tracing environment overrides and
retains its log for later analysis. WSL1 is required unless the explicit
development-only WSL2 switch is supplied. The optional `-DumpExecArguments`
switch enables `BW64_EXECDUMP` to print guest argv only at process starts; it
does not enable timing-sensitive syscall or RPC traces. `-TraceSyscalls` is a
separate opt-in for investigating startup syscalls; its timing can change the
launchd behavior, so compare it with the normal probe. `-TraceDyld` enables
Darwin_Computa's `BW64_DYLDLOG` bridge and asks guest dyld to print loaded
libraries, segments, initializers, and API calls. Use it with the marked
libSystem overlay to prove whether the overlaid `libsystem_kernel.dylib` is
actually selected before launchd stalls. `-EnableLaunchdDebug`
adds a temporary overlay containing `.launchd_log_debug`, which asks launchd
to write its own internal job-dispatch diagnostics under `/private/var/log`.
The 2026-11-29 probe confirmed that the overlay ZIP is mounted, but produced no
`launchd-debug.root.log`. Darling's pinned `launchd` source only writes its
auxiliary log after `launchd_var_available` becomes true. The normal
(non-embedded) PID 1 path sets that state only after an `EVFILT_FS` event with
`VQ_UPDATE`, followed by a successful `stat("/var/log")` whose mode includes
`S_IWUSR`. In state form, `available := available OR (VQ_UPDATE AND
writable(/var/log))`; until this transition, the debug marker cannot produce
the requested log. Darling's [kqueue architecture](https://docs.darlinghq.org/internals/darlingserver/kqchannels.html)
places most filters in `libkqueue`; `darlingserver` handles Mach-port and
process filters. The pinned submodule is `darlinghq/darling-libkqueue`. Its
[upstream README](https://github.com/darlinghq/darling-libkqueue/blob/master/README.md)
lists `vnode`, `socket`, `proc`, `user`, and `timer`, but not `EVFILT_FS`; the
WSL-side source inventory likewise found no implementation in Darwin_Computa
or darlingserver. Thus a missing `EVFILT_FS` filter remains a plausible later
bootstrap issue, but is not confirmed as the present blocker. The pinned
submodule commit was not available from its promisor remote, so only official
current upstream source was inspected. The exact packaged ABI/version and
launchd `kevent` result still need to be captured before changing this library.

The clean 90-second WSL1 probe on 2026-11-29 stayed alive until its time limit
and exec'd the packaged `launchd` Mach-O. The initial run showed seven
`/bin/sh` helper processes exiting 127 because `xdg-user-dir` is absent, and
Linux syscall 166 returning `ENOSYS` immediately before the launchd handoff.
The Linux x86-64 syscall table identifies 166 as `umount2`
([kernel syscall table](https://github.com/torvalds/linux/blob/master/arch/x86/entry/syscalls/syscall_64.tbl#L166)).
The WSL build patch now treats `umount2` as a no-op, consistent with the
existing `mount` and `unshare` no-ops over the guest's already-private virtual
rootfs. The rebuilt runtime no longer logs syscall 166 as unimplemented and
still passes the `sw_vers` run. In the repeated 90-second probe, launchd was
exec'd and remained alive, but no later child `execve` (such as `launchctl` or
`shellspawn`) was recorded; the seven `xdg-user-dir` failures remained. The
no-op fixed the observed syscall gap without advancing the service-spawn
frontier. `LaunchdProbe -DumpExecArguments` identified the exact seven guest
commands as `/bin/sh -c -- "xdg-user-dir <KIND>"`, for `DESKTOP`, `DOWNLOAD`,
`PUBLICSHARE`, `DOCUMENTS`, `MUSIC`, `PICTURES` and `VIDEOS`; each helper exits
127. Darling's pinned Debian package metadata declares `xdg-user-dirs` as a
dependency of `darling-core` (`darling-source` HEAD `e8de6eb`), and the WSL
Ubuntu host has `/usr/bin/xdg-user-dir`. The initial Boxedwine rootfs omitted
it from both `darling.zip` and `glibc-rootfs64.zip`. The Darling_Computa
`build-darling-zip.sh` now stages the declared helper into future overlays,
and the current test `darling.zip` includes it (SHA-256
`3ab0189ba8e2742b2f27d12c17322619cb099cf3d35d8fba035541f09ab92d4f`). The
packaged `darlingserver` entry is dated 2026-06-09. The local `darlingserver`
source at `e9bbb29` instead reads `user-dirs.dirs` internally, so package and
source provenance still differ.

The helper-present probe exposed the actual shell failure: `/bin/sh` calls
Linux x86-64 `vfork` (syscall 58), which was unimplemented, then prints
`Cannot fork`. The existing `KProcess::forkProcess64` already deep-copies the
64-bit address space, but the dispatcher did not route `fork` or `vfork` to
it. WintOS now routes both calls there. `vfork` uses a private process
snapshot without suspending the parent, an emulator approximation. The
Shebang loader now passes `interpreter [optional-args] absolute-script-path
original-argv[1..]`, matching the Linux script-exec convention. After the
clean rebuild, all seven `xdg-user-dir` helper processes were exec'd and
exited 0. `/sbin/launchd` was then exec'd and stayed alive for 90 seconds, but
no `launchctl` or `shellspawn` child exec was recorded. The next frontier is
launchd's bootstrap/job dispatch and Darwin process-creation RPC; inspect its
specific early-return reason rather than changing the now-working helper path.
An optional 20-second `BW64_SYSTRACE` probe after these patches recorded
launchd pid 40 completing its Darwin-server `sendmsg`/`recvmsg` check-in and
then waiting in `select` on fd 4. The trace showed `epoll_ctl` succeeding,
followed by Linux `select` returning `ENOSYS`; this was the concrete runtime
gap found in that run. WintOS now routes Linux `select` through the existing
`pselect6`/kpoll path, translating `timeval` timeout semantics. Darling's
`KEPoll` readiness propagation was also implemented so registered guest
descriptors can wake its poller. A clean rebuild passed 234/234 x64 and
12/12 Darwin self-tests. The subsequent traced 45-second probe stayed alive
to its time limit and reached the `select` wait without the prior fatal
`KEPoll::waitForEvents not implemented yet` exit. However, no `launchctl` or
`shellspawn` child exec was observed. This proves progress past the previous
fatal path, not correct epoll semantics or successful service bootstrap;
syscall tracing is timing-sensitive and the next bootstrap return condition
remains unidentified.

On 2026-12-01, a source review of the WintOS `select` adapter found and fixed
three ABI/behavior mismatches: ready descriptor count is once per descriptor
even if present in several sets; `POLLNVAL` becomes `EBADF`; and positive
sub-millisecond timeouts round up to kpoll's millisecond resolution instead
of returning immediately. Timeout conversion also saturates before arithmetic
can overflow, and only `POLLPRI` maps to `exceptfds`. A clean WSL1 rebuild
again passed 234/234 x64 and 12/12 Darwin self-tests. A new 45-second
`launchd` probe again reached its configured limit after launching all seven
`xdg-user-dir` helpers successfully and starting PID 40 as `/sbin/launchd`;
no `launchctl` or `shellspawn` child was recorded. This demonstrates that the
corrected path preserves the prior startup frontier, not full `select`
conformance or service bootstrap.

A second 30-second WSL1 probe enabled launchd's debug marker and retained
`/tmp/wintosh-launchd-probe.tkyX8c`. It again executed the packaged launchd
Mach-O without a `launchctl`/`shellspawn` child. The temporary overlay contains
the zero-byte `.launchd_log_debug` trigger but no resulting launchd log file;
this switch did not expose a dispatch reason in the current package. The next
useful diagnostic needs source-level logging at DarlingServer RPC dispatch or
a launchd build matching the installed rootfs, rather than another identical
marker-only run.

The Darling Mach-O runpath scan remains useful for dependency diagnosis, but
its stale CI paths are not established as the reason the bootstrap job is not
spawned. Do not rewrite packaged Mach-Os until imports and installed targets
have been checked and a runtime failure is tied to a specific missing path.

## Launchd source comparison (2026-12-01)

The system bootstrap plist files are present in the Darling overlay, including
`org.darlinghq.shellspawn.plist`; the packaged `launchctl` and `sbin/launchd`
Mach-Os are also present. The previous “missing service payload” hypothesis
is therefore not supported by the filesystem inventory.

The local Darling source checkout is at `e8de6ebf4d201b94e6a6188a958ce4beccc90399`
(2026-11-24), but its sparse checkout originally excluded `src/launchd`. That
path has now been added for read-only inspection. In this source revision,
`launchd.c` calls `jobmgr_init()`. `jobmgr_init()` creates the root job manager;
`jobmgr_new()` creates the system bootstrapper and immediately calls
`job_dispatch(bootstrapper, true)`. The dispatch path calls `job_start()`,
whose first process-creation operations are `socketpair()` and then
`runtime_fork()`; `runtime_fork()` calls `fork()`. This source path predicts
visible process-creation activity if it is reached, but it does not prove that
the older packaged executable follows this exact path.

The overlay's launchd Mach-O is timestamped 2026-06-09, whereas the inspected
Darling source checkout is from 2026-11-24. The 2026-12-01 trace still shows
PID 40 exec the packaged `/sbin/launchd`, but no `launchctl`/`shellspawn` exec
or `socketpair`/`fork` activity after its startup banner. Thus the remaining
question is whether the packaged launchd reaches the expected bootstrapper
dispatch and, if it does, which Darling syscall/RPC path prevents its first
`socketpair` or `fork`. The trace also shows launchd's DarlingServer RPC
`pthread_canceled` returning `-38` (`ENOSYS`); the June packaged server logs
`TODO: ... PthreadCanceled::processCall()`. In the local DarlingServer source
checkout `e9bbb293bd81e3197d241137cd0408b14cb32a81` (2026-11-23), that handler
delegates to `Thread::pthreadCanceled()` and the duct-tape thread layer. This
is a concrete source/package mismatch and a candidate runtime gap, but the
trace alone does not establish that it blocks `job_start()`. The source's
`dtape_thread_pthread_canceled()` updates Darwin cancellation flags for actions
1/2 and consumes a pending cancellation for action 0. Decoding the 20-byte
`BW64_RPCDUMP` request against the generated RPC header (four 32-bit words:
call number, PID, TID, architecture) shows that the fifth word is the body
field `action`; the saved call-31 requests use `action=0`. Thus the packaged
`ENOSYS` response hits the pending-cancellation check path, not the set-state
path. Darling libpthread only makes that query at its interrupted-cancellation
exit check; its nonzero error result prevents the cancellation exit. This is a
real compatibility gap but does not, by itself, explain why launchd never
starts the bootstrap job. The RPC caller continues with further activity, so
we still need a trace at `job_dispatch` and the Darwin `socketpair`/fork RPC
boundary to find the launchd blocker. A fresh 30-second WSL1 diagnostic on
2026-12-01 retained `/tmp/wintosh-launchd-probe.wpDHSD`: its 104 outgoing
RPC dumps include four call-31 requests with `action=0`; three have visible
`-38` replies. The fourth was still awaiting its reply when the bounded probe
stopped, so no return is inferred for it. The same trace has an outstanding
RPC on launchd thread 41 at shutdown. These are trace observations only; the
current DarlingServer source schema has since evolved and its numeric call IDs
must not be applied directly to the June packaged binaries.

No root-cause fix is claimed yet. On 2026-12-01, Darling's pinned bootstrap
headers and submodules were restored into the sparse WSL checkout, including
`src/buildtools`, `src/hosttools`, `basic-headers`, `src/include` and the
pinned `bootstrap_cmds`, XNU and libpthread submodules. With `libxml2-dev`,
Bison, Flex and Clang installed in Ubuntu WSL1, the official MIG `migcom` and
`migexe` targets built successfully. The missing `mig()` definition was
supplied by including Darling's `cmake/mig.cmake` through a temporary CMake
injection file. The standalone DarlingServer then configured and its
`darlingserver` target built to 100% in `/tmp`.

A separate instrumented DarlingServer source copy and build were kept under
`/tmp`; the pre-existing uncommitted edit in the original
`darlingserver-source/src/darlingserver.cpp` was preserved. The resulting
server was packaged as `/tmp/wintosh-instrumented-darlingserver.zip` and the
runtime confirmed loading that overlay. Its current RPC marker did not appear
in the Boxedwine startup log, so that instrumentation has not yet identified
the launchd blocker and should not be treated as a successful dispatch trace.
The workspace helper `tools/apply-darling-server-dispatch-trace.py` can add
temporary begin/end markers to an explicitly supplied DarlingServer source
copy; it must only be used with a disposable build and overlay.
The RPC-dump observation above applies to the June packaged server. The newer
source-built DarlingServer used in the latest probe implements call 31, but it
still does not reach a service child under the current no-op mount
implementation. Its current blockers and next integration boundary are
recorded below. No GitHub push or release was made.
## Local build evidence

On 2026-12-01, the WSL1 runtime patch chain was extended after tracing exposed
two missing pieces in the existing Darwin_Computa code. Linux
`clock_gettime64(CLOCK_MONOTONIC)` had been returning wall-clock time, while
timerfd deadlines were also interpreted in the realtime domain. The patch now
keeps monotonic time and timerfd deadlines in one clock domain, including
absolute timer setup, expiry notification, disarming, and read-to-consume
semantics. A clean local WSL1 build passed the x64 self-test (234/234) and
Darwin Mach self-test (12/12).

The next trace showed `mldr` calling Linux syscall 434 (`pidfd_open`) after
launchd startup. Darwin_Computa already had a `KPidFd` implementation, but its
x64 syscall dispatcher lacked the case, so the call returned `ENOSYS`. The
build patch now wires that implementation into dispatch and rejects unsupported
flags. The next clean build passed the same self-tests; a fresh 40-second
debug probe no longer reported the unimplemented `pidfd_open` syscall and
executed the packaged `launchd` Mach-O. Darling's server log recorded the
`launchd[1] has started up` banner. The probe still ended at its time limit and
did not record a `launchctl` or `shellspawn` child, so service bootstrap and
GUI readiness remain unverified. Probe logs are retained under `/tmp` in the
Ubuntu WSL distribution. No GitHub push or release was made.

On 2026-11-25, Ubuntu was converted to and verified as **WSL1**. The Darwin_Computa checkout was copied from the Windows workspace into `/home/tarek/Darwin_Computa` so compilation runs on the WSL Linux filesystem. Its x86-64 Linux target was rebuilt with `BOXEDWINE_GUEST_X64=1` and `BOXEDWINE_DARWIN=1`; `--x64-selftest` passed 234/234 and `--darwin-selftest` passed 12/12. GCC 15 required a one-line packed-field value copy in this disposable WSL checkout; the Windows source checkout was not modified.

The official Darling package zips were present in the local rootfs. In WSL1, the real `/usr/bin/sw_vers` Mach-O loaded through `mldr`, ran under `darlingserver`, and exited with status 0 after printing `ProductName: macOS`, `ProductVersion: 11.7.4`, and `BuildVersion: Darling`. This is the first verified Mach-O command-line program through the Darwin_Computa/Boxedwine/Darling path on WSL1. The direct-init service stays alive after the guest exits; the new WintOS supervisor detects the guest exit, returns its status and force-stops its own Boxedwine process. A graceful shutdown protocol is still missing. Logs also include unsupported shared-memfd behavior, missing `xdg-user-dir`, and Linux syscall 166. This does not demonstrate a GUI app or complete Darling compatibility.

The WSL1 build and supervised `sw_vers` run were verified on 2026-11-25. On 2026-11-29, clean rebuilds with the complete Darwin x64 defines succeeded; the latest build strips the stale experimental call-31 rewrite and includes the `umount2` no-op, `fork`/`vfork` dispatch, corrected shebang argv, and opt-in `BW64_RPCDUMP` logger. The x64 self-test passed 234/234 and the Darwin self-test passed 12/12. The PowerShell launcher passed multi-argument `echo` before the latest build, and after it the `sw_vers` smoke run again printed macOS 11.7.4 / Darling. GUI windows, AppKit, graphics, normal launchd service bootstrap, binary stream fidelity, stderr fidelity, and broad application compatibility remain unverified. Do not label this a full macOS runtime.

## WSL1 launchd follow-up (2026-12-01)

The newer DarlingServer was built in a disposable source/build tree and loaded
from a temporary ZIP placed before the base archives. This ordering is required
because Darwin_Computa's `FsZip` keeps the first matching node. Its
`pthread_canceled` handler is implemented in this newer source; the stale
`TODO`/`ENOSYS` observation above describes only the June packaged server.
`capget` and `close_range` still log as unimplemented but do not stop the
server's initial checks.

The WSL1 backend now maps Linux x64 `getgroups`/`setgroups` into Darwin_Computa's
existing single-group model and resolves relative `openat`/`mkdirat` requests
against guest directory descriptors. `mkdirat` also preserves Unix mode bits
on the WSL host filesystem; the `0700` private-directory check depends on this.
Build patches are applied by `tools/Build-DarwinComputaWslBackend.ps1`. The
latest clean local build again passed 234/234 x64 checks and 12/12 Darwin Mach
checks.

DarlingServer now has a disposable WintOS In-Place mode for this WSL1 runtime.
It uses the already materialized `/usr/libexec/darling` prefix, skips mount,
overlay, copy, and procfs-mount setup, and forks `mldr` directly. This avoids
claiming success for Darwin_Computa's mount syscalls, which are still no-ops.
The associated source patch is `tools/apply-darling-inplace-runtime-patch.py`;
the newer server is built outside the tracked Darling source tree and supplied
through a temporary ZIP overlay.

Two host/guest identity differences are handled only in the opt-in in-place
path: the rootfs owner UID is forwarded from WSL, and the server accepts the
Boxedwine-synthesized `SCM_CREDENTIALS` guest UID (1) alongside its own UID and
the forwarded host UID. The actual Boxedwine socket code sets credentials from
the Darwin process's `userId`; this exception is needed because DarlingServer
is a host Linux process while the sender is a simulated process.

The newer DarlingServer's RPC table has three IDs inserted after call 30,
while the packaged June client uses the older table. The disposable adapter
translates legacy calls 31/32 and 33–99 and restores the original wire ID for
replies. In the 60-second run `/tmp/wintosh-launchd-probe.rUXf2e`, the check-in
and `set_dyld_info` RPCs were validated and answered, but the next sequence was
not deterministic: another 20-second run `/tmp/wintosh-launchd-probe.OQHYCX`
observed server replies through wire call 38, while the 60-second run stopped
after the client sent wire call 25. Thus the wire-ID bridge advances the real
Darwin client/server exchange, but repeated full bootstrap is not yet stable.

The WSL1 Unix-datagram and epoll trace found a concrete edge case: DarlingServer
registers its datagram listener as `EPOLLET` while it is permanently writable.
The readiness baseline could retain the old `EPOLLIN` bit when writable stayed
set. `tools/apply-darwin-epoll-readiness-patch.py` now reports against the
baseline sampled by `internal_poll`, and
`tools/apply-darwin-epoll-edge-fix-patch.py` refreshes that baseline before the
poll blocks. Probe support for `--trace-epoll`, `--trace-datagrams`, and
`--trace-poll` is in `tools/probe-darling-launchd.sh`.

The first generation-counter implementation still took its edge snapshot too
late: if the next datagram arrived before `internal_poll` sampled the socket,
the new generation was treated as already observed. The final implementation
stores the last delivered datagram generation on the `KEPoll::Data` entry,
compares against that persistent baseline, and advances it only when an
`EPOLLIN` event is delivered. This preserves an empty-to-nonempty datagram
transition even when the listener remains writable and packets arrive between
poll samples. The patch is applied by
`tools/apply-darwin-dgram-epoll-generation-patch.py` during the local WSL1
backend build.

After that change, the first diagnostic reported `MACH_SEND_INVALID_DEST`
for wire call 38. A later guest Mach-header dump showed nonzero send and
receive port names, so the first error was not enough to conclude that the
bootstrap port itself was missing. Inspection of the RPC reply revealed a
separate, confirmed ABI bug: the legacy client sent call 38, the adapter
dispatched current call 41, but DarlingServer's generated trap reply still
hard-coded 41. Darwin_Computa rejected it as `BAD RECEIVE MESSAGE` (expected
38). `tools/apply-darling-legacy-rpc-ids-patch.py` now also patches the
DarlingServer RPC generator to return `_header.number`, which the adapter
restores to the original wire ID. A disposable DarlingServer rebuild then
answered calls 38 and 39 with IDs 38 and 39 and status 0; the `BAD RECEIVE`
failure disappeared.

The next trace showed why call 8 did not dispatch: the June client sends a
32-byte RPC with two 64-bit handle fields, while the current generated
`set_thread_handles` struct is 40 bytes and has a third `cancel_marked_addr`.
The legacy adapter now zero-extends exactly this older payload, leaving the
new handle null. A rebuilt disposable DarlingServer dispatched call 8 and
answered with status 0. This confirms the stall was an RPC structure-size
mismatch, not a worker-scheduler failure.

After call 8, launchd made additional Mach calls and attempted to execute
`/sbin/launchd` again through `mldr`. The first in-place adapter used a plain
`fork()`, so Darwin_Computa never received `CLONE_NEWPID` and launchd's PID-1
guard rejected this second entry. The adapter now takes the normal
`clone(CLONE_NEWPID | SIGCHLD)` branch in in-place mode; Darwin_Computa already
models that flag by assigning the child `nsPid=1` and its main thread
`nsTid=1`. A new WSL1 probe confirmed this state in DarlingServer's process
trace (`P:14(1), T:15(1)`) and no longer printed the “not meant to be run
directly” message. Disassembly of the packaged launchd Mach-O maps the next
`UD2` at guest RIP `0x100029c34` to `__os_crash` in `launchd_runtime_init`,
after `kevent_mod(demand_port_set, EVFILT_MACHPORT, EV_ADD, ...)` returns an
error. The finite `RLIMIT_NOFILE` fix is active (the kqueue map allocation is
now a small `0x13ff8` mmap), so the remaining failure is the Mach-port kqueue
backend/registration path. The probe has not yet confirmed a `launchctl` or
`shellspawn` child.

The legacy RPC ID/payload adapter and the PID-namespace path rebuilt into a
disposable DarlingServer overlay. The bounded probe confirmed call 8 completes
and launchd now observes PID 1. On 2026-12-01, the full WSL1 runtime build
completed with the x64 self-test passing 234/234 and the Darwin Mach self-test
passing 12/12. The normal `sw_vers` smoke run also passed and printed macOS
11.7.4 / Darling.

Launchd still has not been observed starting `launchctl`, `shellspawn`, or a
service child; no Cocoa window or AppKit app has been demonstrated. This is
not a complete macOS runtime. The rebuilt Darwin_Computa executable is in its
normal WSL build directory; the patched DarlingServer build and its diagnostic
overlays remain temporary under `/tmp`. No GitHub push or release was made.

## Official libkqueue build and runtime probe (2026-12-01)

Disassembly narrowed the packaged launchd failure to its first
`EVFILT_MACHPORT` registration. Darling pins `darling-libkqueue` at
`008d39cb63ad929b13575095cc64069b4b77ad8a`; this source contains the
DarlingServer kqchan-backed Mach-port implementation missing from the old
packaged weak `kevent` fallback.

The original local Darling checkout was sparse and had staged libSystem
deletions, so it was left untouched. A clean detached worktree at
`e8de6ebf4d201b94e6a6188a958ce4beccc90399` was populated with all source and
recursive submodules. After installing WSL's missing FUSE2 dependency
(`libfuse-dev`), configuring `COMPONENTS=core` and building the
`system_kernel` target both succeeded.

The output is a 2.1 MiB universal Mach-O with i386 and x86_64 slices at
`.tmp/darling-clean-build/src/external/xnu/darling/src/libsystem_kernel/libsystem_kernel.dylib`.
Mach-O-aware inspection with `llvm-nm` confirms strong (`T`) definitions for
`_kqueue_impl`, `_kevent_impl`, and the kqchan RPC functions in both slices.
The install name is `/usr/lib/system/libsystem_kernel.dylib`; dependencies are
Darling's system C, compiler-rt, dyld, malloc, and pthread libraries.

A paired, disposable ZIP overlay was then assembled with this Dylib at
`usr/libexec/darling/usr/lib/system/libsystem_kernel.dylib`, plus the already
prepared WintOS In-Place DarlingServer build and its missing Linux shared
libraries. The overlay loaded ahead of the base archives; neither base ZIP was
modified. Both traced and untraced probes reached the first launchd process,
but startup remains blocked. In the traced run, the newest-server log receives
legacy wire call 39, maps it to current call 42 (`mach_port_deallocate`), and
records handler entry without a matching return; no kqchan RPC name appears
before the stall. The earlier `UD2` at guest RIP `0x100029c34` was also
reproduced with the incorrectly placed Dylib, so it does not prove that the new
implementation ran.

This is not yet a successful kqueue or launchd integration. The next step is to
confirm the exact loaded libSystem path and use
`tools/apply-darling-kqueue-entry-trace.py` against the isolated Darling source
tree. Its entry/return markers distinguish `kqueue_impl`, the kqchan RPC call,
and the server response; then resolve the blocked `mach_port_deallocate`
request before repeating the launchd probe. Keep this overlay disposable; do
not install it in the packaged Darling rootfs. Even a passing bootstrap would
not demonstrate Cocoa, AppKit, or general GUI app compatibility.

The marked rebuild and a 45-second paired WSL1 probe were run after that
instrumentation. The build again completed successfully. The overlay loaded
ahead of the base archives and the server reached the first launchd process,
but the saved log contained neither `WINTOSH_KQUEUE_IMPL_ENTER` nor
`WINTOSH_KQCHAN_RPC_ENTER` before the `mach_port_deallocate` handler stalled.
This is evidence that the failure occurs before the marked kqueue path, or that
the exact loaded libSystem path still differs from the overlay path; it is not
evidence that kqueue itself failed. The next check is a Mach-O loader/path
trace, followed by the marker probe again.

That loader check is now complete. A 20-second probe with `--trace-dyld` showed
guest dyld mapping `/usr/libexec/darling/usr/lib/system/libsystem_kernel.dylib`
from the corrected overlay path. The probe still stalled before either marker,
so the new library is selected but launchd has not reached `kqueue_impl` yet.
The subsequent mixed-ABI patch below resolves the preceding
`mach_port_deallocate` RPC; the current probe frontier is the waiting Mach
message receive, not ZIP ordering or the Dylib path.

The scripts and this documentation are original Wintosh tooling. Upstream
Darling, WSL, and other referenced projects retain their original licenses;
see the repository license inventory before distributing derived artifacts.

## Latest launchd boundary trace (2026-12-01)

The vchroot trace confirmed that Darling's vchroot RPC returns and `execv`
hands off to `/sbin/launchd`. Launchd then reaches `main`, runtime setup,
network monitoring, and `jobmgr_init`. Its root job manager successfully
registers six root kqueue events and creates the bootstrapper. Earlier, the
first signal registration stalled because Darwin_Computa returned EOF (`0`)
for an empty nonblocking `signalfd`; Linux requires `-EAGAIN` in that case.
`tools/apply-darwin-signalfd-eagain-patch.py` corrects that result, and the
runtime build now contains the fix.

With that fix, `runtime_fork` completes its Mach-port and signal-mask setup,
forks the bootstrapper, and launchd's child executes
`/bin/launchctl bootstrap -S System`. The fork instrumentation confirms the
child address space is copied, scheduled, released, and re-execed. Launchd's
parent also completes `jobmgr_init` and enters its runtime loop. This is the
newest confirmed boundary; it is a real bootstrap process launch, though no
successful `launchctl` bootstrap completion or long-lived service child is yet
shown.

The next trace reached `launchctl`'s process startup. A syscall-results probe
scoped to guest PID 45 shows it scanning the Darling filesystem and issuing
`sendmsg`/`recvmsg` on its high-numbered Darling RPC socket. One untraced run
then ended with launchd PID 40 reporting `mach_msg_overwrite failed
(internally): -107` (`ENOTCONN`) followed by an unsupported guest `UD2` at RIP
`0x8008e5a8a`. A separate RPC-dump run showed the child's check-in request
(call 1) receiving a success reply, followed by several successful RPC
round-trips; its last visible request was call 7, also answered successfully.
The `ENOTCONN` failure therefore is not yet a repeatable boundary and the
available trace does not show a server rejection. The earlier
`KUnixSocketObject::sendmsg unhandled flag=40` warning is also not proven
causal.

Keep the next investigation focused on the parent/child Mach-RPC lifecycle
across the virtual fork. Capture both guest process IDs, call numbers and
replies, plus the DarlingServer dispatch result, in a longer run that reaches
the parent's `mach_msg` failure. DarlingServer registers processes from a
check-in and carries an `is_fork` field; Darwin_Computa's `forkProcess64`
creates a copied virtual process and descriptor table. This is a lead to
verify, not a confirmed root cause. Do not change socket flag semantics based
on the warning alone.

The current evidence shows launchd starting its bootstrap helper, not a
successful system-service bootstrap. It still does not demonstrate a complete
macOS userspace, Cocoa/AppKit, or a GUI application running under Windows.

## DarlingServer RPC credential mismatch (2026-12-02)

The disposable source-built DarlingServer initially stopped at its credential
check because the emulated RPC message reported UID 1 while the emulated
server's getuid() returned 0. A disposable experiment that skipped the
check reached process and thread registration for calls 1 and 33. The
bypass helper has been removed. Discard any overlay built with it before
running another probe. Keep the server credential check intact and compare
the emulated sender UID with the kernel-generated socket credentials. The
temporary server also needed the real `/usr/libexec/darling` install prefix,
an ensured `proc` mountpoint, and the optional `-1` lifetime-pipe sentinel.
These changes are represented by disposable patch helpers in `tools/` and
have not been installed into the packaged rootfs.

The next probe should verify credential agreement with the original server
check enabled. At the end of this run, WSL began returning
`Wsl/E_ACCESSDENIED` even for `wsl -l -v`, so the current log read and further
WSL probes are pending the WSL service becoming accessible again. No GitHub
push or release was made.

Source inspection found that Darwin_Computa's 64-bit Linux `getuid`, `geteuid`,
`getgid` and `getegid` syscalls synthesized zero in Darwin mode, while
`SCM_CREDENTIALS` used the process's stored UID/GID. Its Darwin launcher also
left the `StartUpArgs` identity at the default UID/GID. The new
`apply-darwin-process-credentials-patch.py` seeds all four startup IDs to zero
and makes those four queries read the same `KProcess` fields used for socket
credentials. The build wrapper applies this patch before compiling; it was
also applied to the pinned local Darwin_Computa source snapshot. The WSL build
and follow-up check-in probe have not verified whether this resolves the
mismatch. A clean WSL1 rebuild with the patch completed (234/234 x64 and 12/12
Darwin self-tests). The subsequent 30-second probe reached
`/bin/launchctl bootstrap -S System`, but emitted no service marker before its
timeout; check-in success remains unproven. The server credential-check
bypass remains removed and is not part of this patch.
