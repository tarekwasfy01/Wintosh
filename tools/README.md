# Wintosh porting tools

These scripts support the native Windows port without bundling upstream
Darling source code.

## Darwin_Computa through WSL1

`Invoke-DarlingWslBackend.ps1 -Mode DarwinComputa` routes one Mach-O command
through WSL1, Darwin_Computa/Boxedwine, and Darling. The paired
`run-darwin-computa-once.sh` waits for the guest process exit, forwards its
output and exit status to the PowerShell caller, then stops only the Boxedwine
process it started.
`DSERVER_INIT` accepts a path only, so this mode does not yet pass guest argv.
Pass `-WindowsAppPath <bundle.app>` and optionally
`-GuestBundleExecutable <name>` to copy a Windows app bundle temporarily into
Darling's guest-visible `Applications` directory and run its `Contents/MacOS`
executable. If the executable name is
omitted, the wrapper reads `CFBundleExecutable` from XML or binary Info.plist
using Python `plistlib`, then falls back to the bundle name. The wrapper removes
the temporary staging directory when the run ends.
Before execution it also materializes a requested symlinked system executable
from `darling.zip` or the staged app bundle into the writable Darling rootfs
overlay so its Mach-O target can be launched by the current direct-init path.
See [the backend contract and verified limits](../docs/DARLING-WSL-BACKEND.md).

## Darling Mach-O runpath audit

```bash
python tools/inspect-darling-macho-rpaths.py \
  /path/to/rootfs-darling/dist/darling.zip
```

This read-only scanner reports `LC_RPATH` commands that still point into
Darling's CI build tree. It understands thin and universal Mach-O images and
does not alter the archive. Review all `@rpath` dependencies before changing
or removing any runpath.

For a throwaway runtime override, build Darwin_Computa with
`tools/Build-DarwinComputaWslBackend.ps1`, set
`WINTOSH_DARWIN_EXTRA_ZIP` to an overlay ZIP path in the WSL environment, then
run the normal Darling wrapper. Darwin_Computa mounts this ZIP after its
default layers; the base Darling archive remains unchanged.

The build script also applies an idempotent, opt-in RPC payload logger to
Darwin_Computa's x64 backend. `BW64_RPCSEND=1` logs call numbers and lengths;
`BW64_RPCDUMP=1` adds up to the first 64 payload bytes in hex so a stalled
Darling RPC can be compared byte-for-byte with Darlingserver's generated ABI.
The extra dump is disabled unless the environment variable is set.
The build patcher removes a stale experimental call-31 ABI rewrite if an older
WSL checkout still contains it. No call-31 payload rewriting is enabled: the
saved tracing run is not sufficient evidence for changing this RPC ABI.
It also adds the observed Linux x86-64 `umount2` (syscall 166) as a no-op,
matching the existing no-op `mount` and `unshare` behavior for Darwin_Computa's
private virtual rootfs view. The build wrapper connects Linux `fork` and
`vfork` to Darwin_Computa's existing x64 process snapshot implementation and
fixes script argv so shebang interpreters receive the absolute script path.
The vfork mapping is an approximation: it uses a private snapshot and does not
suspend the parent. When the Darwin_Computa checkout includes its rootfs ZIP
builder, the wrapper also makes that builder stage Darling's declared
`xdg-user-dir` runtime helper.

`apply-darling-legacy-rpc-ids-patch.py <DarlingServer-source>` patches the
disposable upstream DarlingServer checkout used by the WSL1 launchd probe. The
June client RPC table is older than the current server table; the patch maps
the inserted IDs and changes generated trap replies to echo the restored wire
ID. This avoids returning current call 41 to a client waiting for legacy call
38. It also zero-extends the older two-handle `set_thread_handles` payload to
the newer three-field layout. Keep the patched server build in a temporary
overlay; this helper does not replace or modify the upstream Darling package
in the rootfs.

The current launchd probe no longer stalls at the earlier EPOLLET datagram
edge, returns matching legacy call IDs, and completes call 8 after adapting
its old payload. The in-place patch now also uses DarlingServer's
`clone(CLONE_NEWPID | SIGCHLD)` path, allowing Darwin_Computa's PID overlay to
make launchd appear as PID 1. The probe confirms PID 1 and passes the former
“not meant to be run directly” guard, then hits an emulator `UD2` at guest RIP
`0x100029c34` in `launchd_runtime_init`: `kevent_mod` fails while registering
`EVFILT_MACHPORT` on the demand port set. The finite `RLIMIT_NOFILE` change is
active, so the next implementation area is Mach-port kqueue registration and
delivery. The full WSL1 runtime build passed (234/234 x64 and 12/12 Darwin Mach
self-tests), and `sw_vers` prints macOS 11.7.4 / Darling. No
`launchctl`/`shellspawn` service child or Cocoa window was observed; see the
backend report for the tested frontier.
The Linux `select` adapter translates poll readiness back into all three
`fd_set`s, counts each ready descriptor once, maps invalid fds to `EBADF`, and
rounds positive timeouts up to kpoll's millisecond granularity. These changes
passed a clean WSL1 build; the current launchd probe is a smoke check, not an
exhaustive syscall conformance test.

To capture a clean baseline of normal `launchd` startup in WSL1, run:

```bash
bash tools/probe-darling-launchd.sh /home/<user>/Darwin_Computa 90
```

From Windows PowerShell, the same bounded probe is available through the
backend wrapper:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\Invoke-DarlingWslBackend.ps1 `
  -Mode LaunchdProbe -Distribution Ubuntu `
  -ComputaRoot /home/tarek/Darwin_Computa -ProbeDurationSeconds 90 `
  -DumpExecArguments
```

This deliberately omits `DSERVER_INIT` and clears the syscall/RPC tracing
switches that distorted the earlier launchd timing. It stops only the
Boxedwine process it started and keeps the full log under `/tmp`, reporting
`execve`/exit records and any launchd or service markers found. Use the
untraced baseline first. `-DumpExecArguments` enables only the existing
`BW64_EXECDUMP` argv logging on process starts, without enabling syscall/RPC
tracing.
For a timing-sensitive syscall diagnostic, add `-TraceSyscalls` to the
PowerShell launchd probe. Compare that log with the untraced run because
syscall logging can alter launch timing.
For syscall return values from one guest process, add
`-TraceSyscallResults -TracePid <guest-pid>`; for example, the observed
launchd PID in one run was `40`. The PID can differ between runs. This
diagnostic narrows result logging to readiness and wait syscalls, but still
changes timing; use it after saving an untraced baseline.
To log Darwin RPC call numbers and payload lengths, add `-TraceDarwinRpc`.
This uses Darwin_Computa's `BW64_RPCSEND` instrumentation and is useful when
the Linux syscall trace reaches idle but launchd does not spawn a child. It
does not include payload bytes, unlike the more intrusive `BW64_RPCDUMP`.
For a one-off payload sample, add `-DumpDarwinRpc`; it dumps up to 64 bytes
per RPC and changes timing more significantly.
Add `-EnableLaunchdDebug` to mount a temporary overlay with launchd's own
`.launchd_log_debug` switch; inspect `/private/var/log/launchd-debug.root.log`
in the Boxedwine writable rootfs afterward for job-dispatch return reasons.
The 2026-11-29 probe confirmed the overlay is mounted but did not produce that
file. Darling only opens auxiliary launchd logs after PID 1 marks `/var/log`
available, which normally follows filesystem/mount setup. Because the
`launchctl` bootstrap child is itself missing, an absent log is expected until
that state transition occurs; use the probe's console/RPC records to inspect
the earlier failure.

## Mathematical capability report

`python tools/porting_matrix.py` composes Boolean transformation bounds for
the native and Darwin/Linux/WSL1/Windows routes. Supply CTest JUnit results
to enable bounded native evidence; without results all implemented rows
remain unproven. See [the model and commands](../docs/porting/MATHEMATICAL-MODEL.md).

## MIG inventory

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Scan-MigDefinitions.ps1 `
  -SourceRoot .\darling-source `
  -OutputCsv .\build\mig-definitions.csv
```

The inventory records paths, SHA-256 values, detected subsystem/routine names,
and an explicit upstream-license review marker. It does not copy, transform,
or relicense upstream files.

## Stub registration fragment

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\Generate-MigRegistry.ps1 `
  -InventoryCsv .\build\mig-definitions.csv `
  -OutputCpp .\build\generated-mig-registry.cpp
```

Generated entries are empty integration stubs with local IDs. They are not
Darwin implementations and must be replaced or completed after reviewing the
corresponding upstream definitions and licenses.

## Bounded i386 Mach-O linker

`python tools/link_i386_macho.py --output app.macho main.o helper.o` accepts
little-endian i386 `MH_OBJECT` files. It combines each input's `__TEXT,__text`,
optional `__TEXT,__StaticInit` code, separate optional `__TEXT,__cstring` and
`__const` sections, and optional `__DATA,__data` and zerofill sections plus
`__DATA,__mod_init_func` / `__mod_term_func`, resolves external
definitions between those sections, and supports 32-bit
`GENERIC_RELOC_VANILLA` PC-relative and absolute references plus paired
scattered `GENERIC_RELOC_SECTDIFF` and `GENERIC_RELOC_LOCAL_SECTDIFF` fields
used by PIC code. Zerofill and
`__common` storage are placed in the zero-initialized data segment; absolute
pointers receive dyld type-2 rebases for the image slide. It resolves bounded
`__IMPORT,__pointers` slots against supplied objects and emits local function
stubs plus bind opcodes for unresolved PC-relative calls. Those calls resolve
only if Wintosh's host-symbol table exports the requested Darwin name; this
does not load Darwin shared libraries. Constant-section bytes are emitted in
a `__TEXT,__const` section in the non-writable `__TEXT` segment. Other
relocation forms, dylibs, CRT, and frameworks remain outside this prototype.
It emits a segmented `MH_EXECUTE` and drops unsupported
metadata such as unwind sections. Two-object call and data fixtures, plus
single-object initialized and zero-initialized global fixtures, ran in Wintosh
and returned 42. `__cstring` pointer and direct references returned 65 and 66.
Host-bound `_puts` and `_printf` calls also ran; the formatted guest returned
3. A heap guest called `_malloc`/`_free` and returned 42, `_exit(23)` terminated
with status 23, and `_atexit` ran a cleanup callback that called `_puts` after
`main` returned 3. A libc guest also copied `ABC` with `_memcpy`, checked
string lengths, read `WINTOSH_FIXTURE=42` through `_getenv`, and returned 42.
The same fixture compiled as PIC returned 42 as well. These are host exports,
not a complete libSystem. Separate PIC `main` and `helper` objects linked and
ran in either input order, returning 84 after a local literal access.
A constructor guest whose `__mod_init_func` set a global before `main` returned
42, proving that the emitted section reaches Wintosh's initializer phase.
A linked `__mod_term_func` fixture ran after `main`, printed `guest terminator`,
and preserved the constructor guest's status 42.
A mixed read-only guest containing both `__const` and `__cstring` ran and
returned 40 after dereferencing the CString pointer.
A no-standard-library C++ guest also constructed a global object before `main`
and ran its `___cxa_atexit` destructor afterward, printing `cxx destructor`
while preserving status 42. `___dso_handle` is represented by a guest-local
zero-fill cell. This is limited C++ object-lifecycle evidence, not a full C++
runtime. A compiler-generated `_Thread_local` integer used an i386
`GENERIC_RELOC_TLV`, `__thread_data`, `__thread_vars`, and `__thread_ptrs`;
Wintosh initialized its Darwin TLV descriptor through an i386 register-to-stack
bridge and returned 42 after changing the initialized variable from 40 to 42
and adding it to a zero-initialized TLS variable. The reusable check is
`wintosh-windows/tests/i386_tlv_e2e.ps1`; it requires Clang, Python,
and a Win32 runner. The same check also runs a `pthread_create`/`pthread_join`
worker: it receives the initial value 40, changes its copy to 77, and leaves
the main thread's value at 9. This proves one static C TLV image on two threads,
not multiple images or dynamic loading. A separate C++ fixture now exercises
thread-local construction and destructor registration on a worker; run it with
`wintosh-windows/tests/i386_cpp_tlv_e2e.ps1` and the same Clang, Python, and
Win32 runner inputs. It expects guest exit 42 after `pthread_join` observes the
worker's destructor completion. This remains a single i386 ABI case, not broad
C++ runtime compatibility.
See
[LINKER-RESEARCH.md](../docs/porting/LINKER-RESEARCH.md) for the exact contract.

The scripts and this documentation are original Wintosh tooling. Upstream
Darling, WSL, and other referenced projects retain their original licenses;
see the repository license inventory before distributing derived artifacts.

The WSL1 Darling launchd investigation maps the packaged `UD2` to a failed
Mach-port `kevent_mod` during `launchd_runtime_init`. A clean detached Darling
worktree at the pinned source commit now builds `system_kernel` successfully
with the official `darling-libkqueue` implementation. Its universal Mach-O
contains i386 and x86_64 slices, with strong `kqueue_impl` and `kevent_impl`
exports in each. A disposable paired DarlingServer/libSystem overlay loads in
WSL1, but launchd remains blocked in an early Mach-port RPC and no kqchan
operation has yet been confirmed. `apply-darling-kqueue-entry-trace.py` adds
temporary markers in an isolated source tree for the next probe. No packaged
rootfs was changed. The marked rebuild succeeded, but its probe stalled before
either marker appeared, so the exact loaded libSystem path still needs a loader
trace. The follow-up `--trace-dyld` probe now confirms that dyld maps
`/usr/libexec/darling/usr/lib/system/libsystem_kernel.dylib` from the corrected
overlay path; the stall is before `kqueue_impl`. See
`docs/DARLING-WSL-BACKEND.md` for the trace and next integration gate.

`apply-darwin-process-credentials-patch.py <Darwin_Computa-root>` aligns
Darwin mode's startup UID/GID with the process fields used to generate Unix
socket peer credentials. It also makes `getuid`, `geteuid`, `getgid` and
`getegid` report those stored fields instead of synthesizing root. The build
wrapper applies it before compilation. This addresses a source-level
credential inconsistency. A clean WSL1 rebuild passed (234/234 x64 and 12/12
Darwin self-tests); the bounded launchd probe reached `launchctl bootstrap`
but emitted no service marker before timeout, so DarlingServer check-in is
still unverified.
