# Complete current workspace state

This document contains dated evidence snapshots; later updates supersede older
test-count and feature-status statements. As of 2026-11-24, the configured
Clang build registers 78 CTest cases. The latest focused CoreFoundation set
passed 4/4; this does not assert that the full suite passed at this revision.

## Launchd bootstrap in WSL1, 2026-12-01

The WSL1 Darwin_Computa build now passes Darling's launchd root job-manager
setup, registers six root kqueue events, completes the bootstrapper fork, and
executes `/bin/launchctl bootstrap -S System`. A Darwin_Computa `signalfd`
compatibility patch changed an empty nonblocking read from EOF to `EAGAIN`,
matching Linux semantics; the rebuilt runtime crosses the prior signal-event
stall. Darling RPC tracing shows the launchctl child's check-in and several
subsequent RPC replies succeeding. A separate bounded run reports a launchd
`mach_msg_overwrite` `ENOTCONN` followed by an unsupported guest `UD2`, so
service bootstrap is not yet demonstrated. See
[`DARLING-WSL-BACKEND.md`](DARLING-WSL-BACKEND.md) for trace IDs and the next
RPC investigation. No GUI, Cocoa/AppKit app, or full macOS runtime has been
verified.

## Darling backend on WSL1, 2026-11-25

Ubuntu was converted to WSL1 and reports version `1`. Darwin_Computa was
copied into `/home/tarek/Darwin_Computa` and rebuilt there with the x86-64 and
Darwin compile definitions. Its `--x64-selftest` passed 234/234 and
`--darwin-selftest` passed 12/12. GCC 15 required copying the packed ELF
`e_machine` field to a local value before formatting; this compatibility edit
was made only in the WSL build copy, not the Windows source checkout.

The real Darling `/usr/bin/sw_vers` Mach-O then ran under the WSL1
Darwin_Computa/Boxedwine path via `mldr` and exited with status 0, printing
macOS 11.7.4 (`BuildVersion: Darling`). The `darlingserver` parent stayed
alive after that guest command. A WintOS one-shot supervisor now detects the
guest exit, returns its status, and force-stops only the Boxedwine process it
started. `/usr/bin/false` also returned guest status 1 through the PowerShell
launcher, confirming nonzero status forwarding; a graceful service shutdown
protocol remains open. Unsupported shared
memfd behavior, a missing `xdg-user-dir`, and Linux syscall 166 remain visible
in the trace. This verifies one CLI Mach-O path, not launchd, AppKit, GUI
output, or general app compatibility.

Follow-up CLI checks confirmed `uname` returns `Darwin`, `date` returns a
formatted timestamp, and `defaults` reaches its argument-validation path
(expected status 1 without arguments). `/usr/bin/whoami` is a symlink to `id`
in the Darling package. The PowerShell launcher detects a symlinked system
executable in `darling.zip`, copies its target into the writable rootfs
overlay, and then launches it; `/usr/bin/whoami` returned `0` with this
workaround.

The PowerShell launcher also accepts a Windows `.app` directory plus an
`Contents/MacOS` executable name, discovered from XML or binary Info.plist
(or an explicit override). A bundle-shaped `WintoshProbe.app`
containing the `sw_vers` Mach-O was copied into a unique temporary Darling
rootfs directory, launched successfully, and removed afterward. This verifies
the staging and path-translation mechanism only. Binary Info.plist
`CFBundleExecutable` discovery and a bundle name containing spaces were
exercised by successful staged runs. A further fixture with a relative
`Contents/MacOS` symlink to a Mach-O under `Contents/Resources` also launched
successfully after the launcher materialized the target in the writable
overlay. Real bundle resource/framework links, argv, XML-plist execution, and
GUI behavior remain unverified.

## ARM64 CoreFoundation data imports, 2026-11-24

The ARM64 loader classifies resolved host targets with `VirtualQuery`:
executable targets use per-image SVC trampolines, while committed readable
non-executable regions are registered in guest memory with matching
writability. The CoreFoundation allocator fixture now passes the imported
`kCFAllocatorUseContext`, allocates and frees allocator-object storage through
guest callbacks, and passes the focused CoreFoundation test set. This does not
make arbitrary host-global object layouts or stored host function pointers
Darwin-compatible.

## ARM64 Objective-C Blocks ABI, 2026-11-24

The ARM64 Objective-C end-to-end fixture now compiles and invokes Clang block
literals through the Dynarmic backend. Coverage includes a global block, a
copied scalar-capture stack block, an object-capture block, and a copied
`__block` scalar capture. Guest block copies use a host allocator whose ranges
are registered in the bounded ARM64 address map; copy/dispose and Byref
callbacks return through the guest dispatcher. Mach-O Blocks imports use the
same SysV host ABI bridge as Objective-C and memory imports. Full libclosure,
weak-reference behavior, arbitrary block signatures, and asynchronous block
lifetime remain unverified.

## ARM64 guest imports on x64 Windows, 2026-11-23

The optional Dynarmic backend now has an ARM64 host-import trampoline path.
ARM64 imports are rebound to per-image guest stubs that load a 32-bit import
identifier and issue `SVC #0x82`; the execution loop resolves that ID to a
symbol adapter and resumes the guest with its result registers updated.
`objc_msgSend`, `objc_msgSendSuper`, and `objc_msgSendSuper2` use the existing
Objective-C type-encoding dispatcher with the Darwin variadic stack. Selected
scalar and pointer imports (`malloc`, `free`, retain/release, `strlen`, and
memory routines) have adapters. Other host imports fail closed with their
symbol name.

The local Release build of `wintosh.exe` and its host library succeeded. The
source-derived ARM64 Mach-O fixtures call imported `_strlen` through the SVC
trampoline and invoke a guest-compiled class method through `objc_msgSend`; both
exit with status 42 on x64 Windows. The Objective-C fixture covers compact
relative method lists, selector references, two integer arguments, one double
argument, object identity, pointer dereference, seven integer arguments
(including one stack-passed argument), and integer/double guest returns through
`objc_msgSend`. It also verifies two- and four-double homogeneous floating
aggregates and a 24-byte structure returned through the ARM64 indirect-result
register. A guest Objective-C method also performs nested `sel_registerName`,
`objc_msgSend`, and `_strlen` imports while executing, including recursive guest
method dispatch. These fixtures do not establish the general Objective-C ABI,
arbitrary aggregates, arbitrary block signatures or variadic callbacks,
framework startup, or arbitrary macOS application support. Guest callbacks also allocate, write, read, and free
heap memory through nested `_malloc`/`_realloc`/`_free` imports; allocations
are registered in the bounded guest address space and their mappings are
updated or removed on resize/free. Imported ARM64 `_mmap`/`_munmap`/`_mprotect`
calls now register guest mappings with the CPU backend, apply guest
read/write/execute permissions, and remove page-aligned anonymous subranges
while retaining the mapping's remaining intervals. Placeholder-backed file
views now split into surviving left/right mappings; writable private views
snapshot and restore retained bytes and protections, using temporary memory
proportional to the view size. The Objective-C e2e fixture writes and reads a
three-page anonymous mapping, unmaps its middle page, rejects a repeated
unmap, and then unmaps both remaining pages. Raw `svc #0x80` syscall 73 and the
imported `_munmap` bridge both operate on that shared interval state. The fixture also
exercises guest `open`/`write`/three-page `mmap(MAP_SHARED)`/middle-page
`munmap`/`lseek`/`read`/`close`, verifies that both retained views persist,
then performs a three-page `MAP_PRIVATE` split and checks COW retention without
changing the file.
Non-fixed file-backed views now use Windows placeholder replacement when
`VirtualAlloc2`, `MapViewOfFile3`, and `UnmapViewOfFile2` are available. That
allows Darwin page-aligned file offsets even when they are not aligned to
Windows' 64 KiB allocation granularity; the view is tracked with its mapping
owner and can be released as a complete view. Older Windows versions fall back
to the allocation-granularity-aligned `MapViewOfFile` path. File-backed partial
`munmap` is supported on the placeholder path; fallback views remain whole-view
only. On placeholder-capable Windows, file-backed `MAP_FIXED` can target a
page-aligned address inside a free 64-KiB outer window by splitting that window
into prefix, view, and suffix placeholders. It can also remove a subrange of
one tracked placeholder-backed file view and replace the resulting placeholder
with a new file view; the retained left/right views are reconstructed by the
shared partial-`munmap` path. Host `wintosh_memory_smoke` and the ARM64 guest
`wintosh_arm64_host_import_e2e` now verify occupied middle-page replacement,
content from the new file offset, retained neighbors, file-to-anonymous
replacement with zero-filled private pages, and cleanup. Anonymous-to-file
replacement is verified when the target exactly covers one complete, tracked
anonymous reservation. Partial anonymous-to-file, cross-allocation, and image
replacements remain open. Full syscall error/errno parity remains open. This is
a memory primitive, not a claim that arbitrary macOS apps run.
Raw `SYS_mmap` 197 and imported `_mmap` can replace page-aligned subranges fully
covered by one guest-owned anonymous reservation, including pages previously
set to `PROT_NONE`; raw `SYS_mmap` also recommits a previously unmapped hole,
which imported `_munmap` then frees again. The fixture writes through all
replacement pages. Partial anonymous-to-file, cross-allocation, and image
replacements remain unsupported. Legacy
file-view partial unmapping and full syscall error/errno parity remain
incomplete. Nested Darwin
syscalls, Mach traps, broader import catalog coverage, full framework coverage,
and a reproducible Dynarmic dependency pin remain open.

The Objective-C class-list registrar now resolves guest `class_t` records in
two phases, recursively registering superclass chains before importing method
and ivar metadata. The ARM64 fixture verifies inherited class-method lookup
from `WintoshBase` through `WintoshProbe`. Image tokens track guest class
addresses so unload removes stale mappings. Unregistration computes the full
superclass closure for classes retained by external subclasses, and removes an
image's otherwise unreferenced parent and child classes together. `objc_smoke`
registers synthetic Mach-O records with the subclass before the superclass,
verifies the inheritance chain, then unloads the image and checks that both
registrations disappear. Cyclic or malformed class metadata still cannot be
recovered. Static and dynamic image registration now process class lists before
category lists, independent of Mach-O section ordering. Category method lists
also receive the image slide for selector-reference normalization; an ARM64
Mach-O fixture with an actual `__objc_catlist` invokes a category class method
through `objc_msgSend`. Dynamic image tokens now track category-added methods,
protocol conformances, and properties and remove those additions on image
unload; `objc_smoke` checks that the category stops responding, its property
disappears, and its image-owned protocol is unregistered. Categories can
replace existing instance or class methods; unloading restores the captured
prior implementation, including its type encoding and guest-ABI marker.
Override layers are relinked when images unload out of order; `objc_smoke`
verifies that unloading the older of two images leaves the newer override
active, then unloading the newer image restores the base method for both
instance and class selectors. The same reverse-order test covers two images
sharing a protocol conformance and overriding the same property name: the
newer metadata remains installed until its owner unloads, then the property,
conformance, and image-owned protocol are removed.

Image registration now captures Objective-C `+load` methods separately from
ordinary dispatch. After each image's C/C++ module initializers, the loader
calls class `+load` methods in superclass-first order and then each category's
own `+load` implementation. `objc_smoke` verifies superclass order even when
the subclass appears first in `__objc_classlist`, as well as class-before-
category ordering. The order follows Apple's documented load contract
([`NSObject +load`](https://developer.apple.com/documentation/objectivec/nsobject-swift.class/load%28%29)).
Objective-C message dispatch invokes `+initialize`
once per class, superclass first. The class state machine lets same-thread
recursive messages proceed while other threads wait for initialization to
finish; `objc_smoke` verifies parent-before-child order, reentrancy, and the
one-shot rule. The x64 Dynarmic runner installs a guest-method invoker around
its callback loop, so guest `+initialize` runs as ARM64 code with the original
guest register and stack state. The ARM64 import fixture now gives its base
class and subclass initializers ordered side effects, then verifies the
subclass observes the final order through `objc_msgSend`; the e2e run exits 42.
ARM64 startup now queues each image's `__mod_init_func` callbacks followed by
that image's class and category `+load` callbacks. Once Dynarmic installs the
guest invoker, the queue runs FIFO before the entry point. Class addresses that
also appear in `__objc_nlclslist` are deduplicated against `__objc_classlist`,
so a class's `+load` runs once. The ARM64 end-to-end fixture verifies one
constructor, superclass-first class `+load`, and category `+load` exactly once
and in that order. The same guest-call dispatcher now runs `__cxa_atexit`,
`atexit`, and `__mod_term_func` callbacks on normal return, preserving reverse
registration and terminator order. The ARM64 end-to-end fixture checks visible
markers in that sequence. The ARM64 fixture now also uses guest
`dlopen`/`dlsym`/`dlclose`: a real ARM64 dylib runs its constructor, exports and
executes a function, runs its DSO-scoped C++ exit callback and explicit
`__mod_term_func`, then releases its guest mappings and import thunks. Dynamic
Objective-C class and category `+load` callbacks now run in that guest
dispatcher; the fixture invokes a method from each before `dlclose`. The image
also links to a second ARM64 dylib through `@rpath`, with `@loader_path` in
`LC_RPATH`. That provider itself depends on a third dylib without a local
runpath, exercising inherited root runpaths. The fixture checks leaf-to-root
initialization and reverse termination. This covers one three-image dynamic
graph only; larger graphs and general application bundles remain unverified.
Opening that same client dylib twice returns one image handle and keeps its
initializers and Objective-C registrations alive until the second matching
`dlclose`; the fixture also verifies that the dynamic class disappears after
the final close. Guest `dlopen` resolves `@rpath` using the active guest
executable's `LC_RPATH` entries. ARM64 guest imports also report their guest
callsite PC and inherited runpath stack to the loader: a provider dylib in a
separate directory can load and call a plugin from a second subdirectory via
its inherited `@rpath`, then close it. Images whose own initializers call
`dlopen` before publication remain future work.

## Mach broker update, 2026-11-24

The Windows Release targets `wintosh.exe` and `wintosh_broker.exe` build with
the WIPC version-8 Mach reply-port transport. Brokered send requests now carry
the local/reply-port capability and disposition independently from body
descriptors; receive reconstructs the reply right in the receiving process.
This is a selected Mach IPC slice, not proof that arbitrary Cocoa applications
run. Voucher rights, full XNU lifecycle behavior, and end-to-end runtime
coverage remain open.

Mach port destruction now delivers a registered no-senders notification before
receive-right teardown consumes the port's notification registration. The
Mach ABI smoke reaches and confirms this transition. The broker OOL fixture
uses the Darwin four-byte descriptor boundary and passes its send/receive round
trip. Port descriptor coverage now validates single and multiple descriptors,
send-right copy/move, send-once move, receive-right copy/move, and make-send.
`MOVE_RECEIVE` now moves the receive right into transit and the receiving side
restores it. The complete `wintosh_mach_abi_smoke` executable passes. This
local ABI slice still does not establish complete XNU lifecycle or arbitrary
Cocoa application compatibility.

## CoreFoundation timer tolerance, 2026-11-24

The guest resolver now exports `CFRunLoopTimerGetTolerance` and
`CFRunLoopTimerSetTolerance`. A finite, nonnegative tolerance delays an
eligible timer only within its allowed window; run-loop deadline calculation
uses `fireDate + tolerance`, while the public next-fire-date APIs keep the
nominal scheduled date. Invalid tolerance values are ignored. The focused
CoreFoundation smoke creates, configures, schedules, fires, and invalidates a
one-shot timer, and verifies the nominal date remains unchanged when tolerance
is set. The full framework/API surface remains partial.

The focused smoke registers repeating and one-shot `CFRunLoopObserver`
instances and confirms entry, before-timer, before-source, before-wait,
after-wait, and exit callbacks in order. A new Clang-only
`wintosh_corefoundation_runloop_e2e` compiles and links an original x86_64
Mach-O fixture, then executes its repeating and one-shot callbacks from guest
memory through the loader and CoreFoundation resolver. CTest passed 1/1. The
fixture verifies four repeating activities and one-shot invalidation. The
repeating guest callback compares its received `context.info` against its guest
data address; the one-shot callback verifies non-null context. Context
retain/release callbacks, all observer flags, real AppKit event integration,
and the broader CoreFoundation run-loop contract remain open. The same guest
then creates a one-shot `CFRunLoopTimer`, registers it, and verifies its guest
callback fires once with a non-null context before the timer invalidates. It
also exercises guest calls to the timer tolerance getters/setters, confirms the
nominal fire date stays unchanged, checks invalid negative tolerance rejection,
and runs a repeating timer until at least two callbacks arrive.
The guest then creates and registers a version-0 `CFRunLoopSource`, signals it
twice before running the loop, and verifies the guest perform callback runs
once with the exact guest context. This confirms source signal coalescing for
this local implementation slice. The guest passes `returnAfterSource=true` and
checks the public `kCFRunLoopRunHandledSource` result. A separate guest source
checks the source order query. Another guest source verifies one context retain
and release callback plus the `GetContext` round trip for its info and callback
pointers. The host CoreFoundation smoke checks native schedule/cancel callbacks
on explicit removal and invalidation, including automatic run-loop detachment.
Calling those two callbacks from a Mach-O guest remains unverified.

The guest thread-destructor exports also now use explicit Darwin ABI bridges:
`__cxa_thread_atexit_impl` accepts its DSO handle and registered guest
callbacks are invoked with the guest calling convention at thread exit; newly
registered callbacks are drained in LIFO order during that same teardown. The
x64 Clang and MSVC Release targets build. A registered guest thread destructor
retains its dynamic image, so the final `dlclose` waits until the last such
callback has run before unmapping it. Initializer-time registrations before
image publication and callback-record allocation failures use a conservative
process-lifetime `RTLD_NODELETE` fallback. Dyld concurrency parity and ARM64
runtime behavior remain unverified.

This file closes the gap between the working directory and the release
documentation. The machine-readable inventory is
[CURRENT-STATE-MANIFEST.csv](../CURRENT-STATE-MANIFEST.csv).

## Contents confirmed on 2026-10-11

- 13 complete reference/source checkouts remain available locally, but are not
  committed to the public Wintosh repository.
- The local primary Darling checkout contains 31,720 files.
- The published `wintosh-windows` overlay contains 83 implementation, header,
  CMake, and smoke-test files; the full Darling checkout remains local-only.
- The license bundle contains 12 files, including Darling GPL text, WSL
  license/notice text, source inventories, and provenance review material.
- Generated x64 and Win32 build trees are present locally and are explicitly
  classified as generated local artifacts, not corresponding source.
- All release documentation is present and linked from
  [DOCUMENTATION-INDEX.md](DOCUMENTATION-INDEX.md).

## Execution boundary

The supported architecture target is the native Windows adapter and runner;
WSL is optional reference/backend infrastructure, not a runtime prerequisite.
On the current host, direct WSL probing returns `Wsl/E_ACCESSDENIED`, so no
WSL-backed Darling execution is claimed or required for the native smoke-test
suite.

The native `wintosh.exe` Release target was built and verified with
`--help`, `--version` (`Wintosh 0.1.1`), and `--diagnose-host`. The host
diagnostic confirms the current x86_64 native target and the fail-closed
boundaries for i386/ARM64 on this host. A repository-owned synthetic x86_64
Mach-O fixture is now bundled, so `--inspect` and native execution are proven
for that controlled fixture; arbitrary macOS binaries remain unclaimed.

The Darwin process-termination export family now includes `_abort`/`abort` in
addition to `exit` and `_exit`. The Windows adapter terminates the current
process directly with the conventional SIGABRT status rather than unwinding
through guest frames; symbol availability is covered by `host_api_smoke`.

The startup/runtime query family now exports
`NSVersionOfRunTimeLibrary` and `NSVersionOfLinkTimeLibrary`. They report the
version-1 Wintosh bridge for `libSystem`/`libobjc` spellings and return `-1`
for libraries that are not bundled; they do not claim Apple binary-version
compatibility.

The classic dyld symbol-query family now also exports
`NSLookupSymbolInImage` and `NSAddressOfSymbol`.  The dynamic-loader smoke
loads a repository-owned Mach-O, locates its image header through the dyld
image list, and verifies that the image lookup returns the same address as
`dlsym`.  Wintosh represents the opaque `NSSymbol` token by that resolved
address; complete Apple symbol-option and lifetime semantics remain open.

The legacy dyld family now additionally covers module lookup/binding
(`NSLookupSymbolInModule`, `NSLookupAndBindSymbol`, and the hint/predicate
variants), image/library addition, and module metadata.  The deprecated
Object-File-Image subset has a Wintosh-owned token with file creation,
definition-count/name queries, symbol-definition checks, and bounded
`NSLinkModule`/`NSUnLinkModule` projection.  These paths are verified against
the repository-owned dynamic Mach-O fixture and use the existing registry for
reference counting.  In-memory object images, deferred bundle linking,
Apple's unload flags, and legacy initializer/error-handler semantics remain
unimplemented; these are deliberately documented boundaries rather than
silent fallbacks.

The runner also provides `--init-prefix <directory>`, which creates the
documented Darwin directory layout (`System/Library/Frameworks`, `usr/lib`,
and the relevant `Library` data roots) without downloading or fabricating
Apple libraries. See [MACOS-DIRECTORY-MAP.md](MACOS-DIRECTORY-MAP.md). The
repository-owned x86_64 fixture now proves `--inspect` and
native execution; real system dylibs and frameworks are still not bundled.

The runtime-provider fixture now verifies a three-image provider chain:
`RuntimeClient.macho` resolves and calls `_libSystemInit` from the repository's
own `libSystem.B.dylib`, which itself depends on the repository's own
`libsystem_platform.dylib`. This proves the native provider graph and call
path, but these files are test providers rather than Apple's system libraries.

The current native CTest inventory contains 70 tests.  The `tlv_smoke`,
`thread_smoke`, `pthread_sync_smoke`, `host_api_smoke`, and
`darwin_windows_broker_smoke` families cover the Windows-backed TLS,
pthread-lifecycle, synchronization, and Mach process boundaries.  A
repository-owned Mach-O provider containing the real section families
`__thread_data`, `__thread_bss`, `__thread_vars`, and `__thread_ptrs` now
exists at `wintosh-windows/fixtures/x86_64/tlv-provider`.  It is generated by
the `--emit-tlv` smoke utility and exercises section mapping and
initialization; it remains synthetic and is not a redistributable Apple
`libpthread` binary.

The latest segmented Clang CTest verification passed the two previously
missing E2E tests (`guest_atexit_e2e` and `guest_cxa_atexit_e2e`) and the
signal test.  In the same verification, `socket_smoke` and the socketpair
portion of `syscalls_smoke` fail with Windows `WSAEACCES` (errno 13) while
connecting the loopback fixture.  An independent native .NET loopback probe
on the same host also binds successfully but receives the identical access
denial on connect, so this is an execution-host socket policy limitation, not
currently evidence of a Wintosh-only socket regression.  `sync_smoke` passes
when run directly but has a timing-sensitive CTest failure in that run.

After moving the Darwin initial stack onto the native thread stack, the
filtered Clang regression passed 66/66 again, including
`wintosh_darwin_start_e2e`. The signal fixture has deterministic waiter
startup, and the CoreFoundation run-loop fixture is lifetime-safe: it waits for
the worker loop to start, records its stopped state before joining, and does
not dereference the thread-local loop after join.  The verified aggregate run
passed all Mach-O, dyld, ABI, framework, Mach IPC, fixture-ladder, and E2E
tests in the preceding stable run.  The four excluded tests remain explicitly excluded:
host-boundary API aggregation, Windows loopback socket policy, the socketpair
host-policy aggregate, and timing-sensitive synchronization.
The same 66-test command was rerun after adding the explicit per-process
Darwin `errno` reset in `DarwinBootstrap::Run`; it again passed 66/66 in
87.26 seconds. This confirms that the initialization change did not regress
the existing Mach-O or ABI paths.
After an experimental pointer-stability change in the Darwin startup buffers
was rejected because it regressed `wintosh_darwin_start_e2e`, that change was
removed. The restored vector-backed implementation then passed the complete
filtered Clang suite again: 66/66 in 110.54 seconds, including DarwinStart,
hello, atexit, TLV, Mach, dyld, Objective-C, and fixture-ladder tests.
The `AF_UNIX` `SOCK_STREAM` socketpair implementation now has a local
Windows-native fallback based on two crossed anonymous pipes, including
descriptor peer tracking, pending-byte readiness tracking, and stream
`read`/`write`, `send`/`recv`, and message-buffer paths.  The `AF_INET`
loopback implementation remains available for callers that explicitly request
it.  Stream descriptors now also support handle-preserving `dup`/`dup2`
semantics, including the paired write handle and peer association.  The
in-memory stream queue now preserves `MSG_PEEK`, validates unsupported message
	flags, and models write-side `shutdown` as peer-readable hangup.  The host
library and focused syscall smoke now build and run cleanly.  The verified run
reports `DARWIN_SYSCALL_FILE_IO=PASS` and `DARWIN_SYSCALL_PIPE_NONBLOCK=PASS`
and covers stream message flags, `MSG_PEEK`, `MSG_WAITALL`, resolver
validation, and shutdown readiness.  RFC-6761 `.invalid` names are handled as
deterministic `EAI_NONAME` cases instead of triggering a slow Windows DNS
retry.  Earlier isolated timing failures in `corefoundation_smoke`
and `runner_smoke` are documented history, not current pass claims.  The suite includes the
Mach-O/dyld, Objective-C/CoreFoundation, errno/signal, Mach IPC, process,
filesystem, socket, terminal, and Windows host-boundary families.  This is a
repository-wide regression result for the current Wintosh implementation, not
a claim of full Darling or macOS compatibility.

The runner smoke now executes a controlled `.app` bundle as well as inspecting
it: the bundle path resolves to `Contents/MacOS/<bundle-name>`, its Mach-O
entry receives the expected single argument, and the process returns exit code
1.  This is a repository-owned bundle fixture; it does not prove arbitrary
real-world application bundles or their Apple frameworks are runnable.

The bundle resolver now honors a simple XML `Info.plist` value for
`CFBundleExecutable` and falls back to the bundle directory name when the key
is absent or malformed.  The runner smoke uses a deliberately different
bundle name and executable name to verify this path.  The fixture also
includes surrounding whitespace and an attribute on the `<string>` tag,
covering these common plist formatting variants without claiming to be a
complete property-list parser.

The runner also reads the common `bplist00` binary format for the
`CFBundleExecutable` string (ASCII and basic UTF-16 strings) and retains the
directory-name fallback for unsupported or malformed plists.  The runner
smoke covers both the formatted XML path and a binary-plist bundle path; this
is intentionally a focused key reader, not a general Foundation plist API.
Binary dictionaries with an extended object count are accepted as well, while
the implementation deliberately remains bounded to the executable lookup.
Malformed binary-plist count metadata is rejected safely and uses the normal
bundle-name fallback rather than being treated as executable metadata.
The runner smoke now executes that malformed-plist fallback path end-to-end.

Framework bundle resolution now also discovers arbitrary immediate version
directories below `Versions/` (in addition to the conventional `Current` and
`A` paths).  The candidates are permission-safe, sorted lexically, and limited
to the bundle's own directory, so this improves real bundle layout coverage
without searching the host globally or fabricating Apple frameworks.  The
layout convention is based on Apple's File System Programming Guide and the
documented system-framework layout; see
[MACOS-DIRECTORY-MAP.md](MACOS-DIRECTORY-MAP.md) and
[ADDITIONAL-REFERENCES-ANALYSIS.md](ADDITIONAL-REFERENCES-ANALYSIS.md).

`MachOImage::HasCodeSignature()` and `wintosh --inspect` now expose whether an
`LC_CODE_SIGNATURE` load command is present.  This is metadata detection only:
Wintosh still does not validate the embedded Apple CodeDirectory or CMS
signature and never treats presence as authenticity.
`CodeSignatureRange()` additionally exposes the validated payload offset and
size for a future verifier, covered by the Mach-O UUID/signature smoke test.

The original ABI-bridge PoC was independently re-run on this Windows x64
host with LLVM 23.1.2: Clang compiled and linked it with the MSVC target, and
the native executable reported `RESULT: PASS` with exit code 0.  Its measured
checks cover eight integer arguments, mixed integer/floating-point arguments,
the hand-written variadic save-area path, host-to-guest callee-saved registers,
and System-V entry stack alignment.  This validates the toolchain and calling
convention PoC only; the later native Clang runner sections below cover the
connected loader and host-export path.

The first loader integration is now present: `ExecuteEntryNoArgs`,
`ExecuteInitializers`, `ExecuteTerminators`, and the compatible `main` entry
are expressed through the Wintosh-owned `abi::GuestFn` aliases.  The initial 58-test
Release run was built with MSVC; on that compiler `GuestFn` is deliberately a
normal function pointer and is never used for a real guest entry.  The real
`CompatibleMain` path now fails closed with
`real Mach-O execution requires a Clang build with System-V ABI support`.
Existing repository fixtures must opt into `SyntheticCompatibleMain` (the CLI
spelling is `--startup-abi synthetic-main`).  This keeps their Windows-ABI
smoke coverage explicit without presenting it as Apple ABI execution.

The bridge now also provides fixed-arity `_puts` and `_exit` export entry
points through `darling_windows_host_symbol`.  After reconfiguring CMake to
pick up the new source file, `wintosh_host_api_smoke` and `wintosh_dyld_smoke`
both pass.  These exports are ready for Clang/System-V guest calls; the
default MSVC build still uses the compatibility ABI fallback; the later
chained and classic Clang E2E gates verify fixed-arity Mach-O import execution.
The bridge translation unit and complete native runner now compile and link
with clang-cl/lld-link and LLVM's integrated assembler on Windows. The Clang
configuration is kept separate from the MSVC build; the latter remains the
supported synthetic-fixture and broad regression configuration.
The new `abi_bridge_smoke` additionally calls `_puts` directly and verifies
that the Mach-O `_puts` lookup returns the same address; the later native
Clang E2E gate covers the guest-call boundary.

The loader now exposes a real x86_64 Clang/System-V `dyld_stub_binder`
trampoline. It preserves the guest register state, decodes the Darwin binder
metadata frame, resolves the active lazy action, and jumps to the resolved
target; without an active matching session it remains fail-closed with an
explicit diagnostic. The trampoline fixture now enters through the exported
binder symbol itself, and `abi_bridge_smoke` plus `dyld_smoke` pass this path.
Chained images still skip the legacy indirect-symbol slot walk because their
pointer locations come from the chained starts table. The MSVC build remains
fail-closed for real guest execution.

The dyld resolver now also checks `Contents/Frameworks` and `Contents/PlugIns`
as scoped fallbacks for `@rpath/...` dependencies of a bundle executable when
the image has no explicit `LC_RPATH`.  The dyld smoke fixture proves the
`Contents/Frameworks` case; this is path resolution only and does not imply
that arbitrary Apple frameworks are executable on Windows.

Framework shorthand resolution also covers versioned bundles through
`Name.framework/Versions/Current/Name` and `Versions/A/Name`; the smoke fixture
proves the concrete `Versions/A` layout.

The Objective-C/CoreFoundation tests verify class and selector registration,
typed message-send bridges, blocks, Foundation values, run loops, and
CoreFoundation collections.  They do not provide an Objective-C exception
unwind ABI: no `@throw`/`@catch` personality routine or `objc_exception_*`
compatibility layer is currently shipped.  C++ exceptions must not be treated
as proof of that Darwin behavior.

The CoreFoundation string comparison gate now also covers the bounded
`kCFCompareBackwards` ordering option in addition to the existing
case-insensitive and backwards-search primitives. It also covers the bounded
ASCII-numeric ordering option for version-like names such as `file2` and
`file10`. This remains byte-oriented for the adapter and is not full
locale-aware Unicode collation.

The Wintosh-owned `objc_exception_smoke` additionally verifies a scoped
callback exception carrier: an Objective-C object can cross the bridge and be
caught by the matching Wintosh adapter, while normal callback return remains
distinct. This is a project-local transition API, not an Apple-compatible
compiler personality or DWARF/SEH Objective-C unwind implementation.

The focused TLS/pthread regression set was rerun on the current Release build:
`wintosh_tlv_smoke`, `wintosh_thread_smoke`, `wintosh_pthread_sync_smoke`,
`wintosh_host_api_smoke`, `wintosh_dyld_smoke`, and `wintosh_macho_smoke`
all pass (6/6).  This is evidence for the Windows host bridge and loader
paths, not evidence that an arbitrary Apple pthread implementation can already
be loaded.

The adjacent startup/POSIX boundary set also passes 5/5 on Release:
`wintosh_errno_smoke`, `wintosh_signals_smoke`,
`wintosh_startup_trampoline_smoke`, `wintosh_macho_entry32_smoke`, and
`wintosh_runner_smoke`.  This verifies the current Windows-backed errno and
signal bridges, the tested startup trampoline, 32-bit entry dispatch, and
runner argument handling; it does not expand Mach-O TLS thunk support.

The executable `TLVClient.macho` currently proves the safe path: all four
Darwin TLS sections are initialized before its entry returns, and the runner
exits with code 0.  A hand-written Mach-O-side call through the initialized
`DarwinTLVDescriptor::thunk` was also isolated experimentally, but still
causes an access violation at the Mach-O-to-host ABI boundary.  That call is
therefore not shipped as a capability claim; the native `tlv_smoke` test
continues to cover the thunk and per-thread resolution directly.  The next
required step is an ABI trampoline with a verified Windows x64 call frame,
followed by a Mach-O-side value and second-thread isolation assertion.

An independent entry sentinel (`mov eax,42; ret`) returned 42 from the loaded
`TLVClient.macho`, confirming that its `LC_MAIN` address is executed.  A
RIP-relative read of the `__thread_data` template did not return the template
byte; that template is copied into per-thread storage and is not ordinary
global data at the section address.  The remaining ABI work is therefore to
reach the per-thread object through the descriptor thunk from Mach-O code.

## What is included in a source release

Include the Windows port source, all documentation, and the `licenses`
directory. Do not vendor the large upstream reference checkouts; link to the
original repositories and keep every applicable license and notice here. A
source release must not silently replace a third-party license with the
Wintosh-original MIT notice.

## What is not claimed

This manifest proves that the current files are present in this workspace. It
does not prove that all 150 Darling external components are license-cleared,
that the NTFS-incompatible Heimdal checkout is complete, that the global build
passes, or that arbitrary macOS applications run on Windows. Those boundaries
remain in [STATUS.md](STATUS.md) and [RELEASE-CHECKLIST.md](RELEASE-CHECKLIST.md).

## First real Clang/SysV Mach-O run on Windows

The project now has a native Clang-cl Ninja configuration that uses LLVM's
integrated assembler for the Darwin-start trampoline when MASM `ml64` is not
available. The MSVC/MASM path remains unchanged. With LLVM 23.1.2,
`build-windows-clang-native3/wintosh.exe` compiled and linked successfully on
Windows.

The supplied chained-fixups fixture was then executed through that Clang build:

```text
hello from guest
NO_ARG_EXIT=0
hello from guest
ONE_ARG_EXIT=7
```

This is the first end-to-end proof of a real x86_64 SysV Mach-O entry and the
fixed-arity `_puts`/`_exit` bridge on Windows. It covers the chained fixture;
the Classic fixture, the controlled binder trampoline, and narrow variadic
exports are covered separately. Darwin `crt1` compatibility, full lazy-binding
protocol parity, and arbitrary Apple frameworks remain unimplemented or
unverified.

The Classic Mach-O fixture now also executes through the Clang build. Its
`__stubs` section is accounted for when walking the indirect-symbol table;
stub entries are consumed as metadata while only lazy/non-lazy pointer
sections are patched. The verified Classic result is likewise:

```text
hello from guest
CLASSIC_NO_ARG_EXIT=0
hello from guest
CLASSIC_ONE_ARG_EXIT=7
```

This proves the current fixed-arity classic binding path for `_puts` and
`_exit`; it does not yet prove arbitrary lazy-binding protocols or variadic
function calls.

The host symbol table now exposes a named SysV `printf` bridge entry. Under the
Clang build, a dedicated x86_64 register-save trampoline translates the SysV
integer/pointer variadic arguments into a Windows helper call. The direct
`abi_bridge_smoke` gate now verifies `%d`, `%s`, `%u`, `%x`, `%X`, `%c`, `%%`,
and newline handling. Floating point, length modifiers, positional arguments,
and the full `printf` format language remain unsupported. The Clang trampoline
also saves the SysV XMM register area and verifies `%f`/`%g` for `double`.
The bridge now accepts the tested `l`/`ll` integer modifiers and `lf` alias.
The MSVC build remains deliberately fail-closed
and reports `SysV variadic printf bridge is not implemented`; it does not run
real SysV guest code.

The Clang CTest suite now also runs `wintosh_macho_printf_e2e`. It generates a
repository-owned temporary Mach-O which imports `_printf`, calls it through the
loader's lazy-binding path, and verifies the output `mach-o printf 7`. This is the
first verified Mach-O-to-variadic-bridge path; it remains a narrow integer-only
fixture. The same test now places that image in a minimal `Printf.app` bundle,
resolves `Contents/Info.plist` and `Contents/MacOS/Printf`, and executes it
through the bundle path. This validates bundle entry resolution, not system
framework compatibility. The native Clang build now keeps a validated
main-image lazy-binding session active across guest entry and exports the
assembler binder entry; without that session it remains fail-closed. The E2E
fixture additionally generates a Mach-O guest whose lazy bind resolves the
`_wintosh_lazy` host primitive during entry and verifies the active session by
exit status.

The follow-up ABI gates now verify the complete controlled boundary: the
session probe observes activation from the binding layer, and the host symbol
table resolves `_dyld_stub_binder` to the exported Clang x86_64 assembler
entry. At that validation snapshot, the full native suite passed 60/60. The
current checkout registers 78 CTest cases; a full run at the present revision
has not been recorded. This is stronger than the earlier metadata-only proof,
but it still does not claim arbitrary
third-party Mach-O lazy stubs, multi-image binder context, or Apple framework
compatibility.

The dynamic-loader family now also exposes `dlopen_preflight`. It validates a
Darwin library through the same bounded Mach-O/dependency/initializer path as
`dlopen`, then releases the temporary validation reference before returning.
Invalid and empty paths remain fail-closed. The host symbol table and the
dynamic-loader smoke both cover this entry point; this is still a bounded
adapter and not a claim of complete dyld preflight diagnostics.

Mach-O `LC_RPATH` parsing also rejects an explicitly empty path entry. This
keeps malformed search-path commands fail-closed before dependency resolution;
normal embedded and caller-supplied RPATHs remain covered by the existing dyld
smokes.

The same fail-closed rule now applies to empty `LC_ID_DYLIB` and
`LC_LOAD_*_DYLIB` names, preventing malformed dependency commands from
entering the resolver with an empty key.

`LC_LOAD_DYLINKER` is now structurally validated and exposed through
`MachOImage::DylinkerPath()`, including bounded and non-empty path storage.
The CLI `wintosh --inspect` now reports `dylinker_path=` as well. The path
remains metadata-only at this stage; actual Darwin `dyld` process replacement
remains outside the Windows adapter.

## Latest verified native adapter families

The current local branch additionally contains a prefix-relative Preferences
adapter. Its tested subset includes application and suite plist domains,
registration and argument values, managed/effective read-only views,
cross-process named-event wakeups, FIFO key events in a `.events` sidecar,
orphaned `.tmp` plist recovery, and reentrant observer snapshots including
observer self-removal and observer addition during delivery. The pthread
synchronization smoke also verifies priority-ceiling attribute propagation and
old-value return behavior. These are Wintosh-original Windows adapters with
their provenance recorded in `PRIMITIVE-MATRIX.csv`; they do not claim the
complete Foundation, notification-center, scheduler, or Objective-C ABI.

Preferences observer delivery now also defers store destruction requested from
inside an observer until the callback snapshot and the active mutation lock
are finished. The callback-destruction smoke covers this lifetime boundary;
the full NSUserDefaults ABI and cross-process observer lifecycle remain open.

External preference reloads now diff the previous and current domain and
deliver changed and removed keys to the local observer snapshot during
`poll_external`/`wait_external`. The cross-process smoke verifies FIFO order,
reloaded values, and callback delivery; native Darwin notification-center
semantics remain outside this adapter.

Preference loading now compares the main plist and orphaned `.tmp` by write
time and selects the newer valid source, covering recovery after an interrupted
replacement even when an older main plist still exists.

The external `.events` queue is now serialized by a named Windows mutex for
both append and drain operations, so concurrent preference writers and readers
cannot interleave truncation or consume partial records. This closes the local
queue atomicity boundary, but not multi-file transactional journaling.

The CoreFoundation collection family now snapshots and retains array, dictionary,
and set values while applier callbacks run. Callbacks may remove or replace
entries from the mutable collection without invalidating the active iteration;
a dedicated mutation test covers all three collection types. This is still
collection-ABI coverage, not the complete CoreFoundation object model.

The same scalar family now rejects non-finite and out-of-range floating-point
to-int64 conversions without invoking undefined behavior, and gives NaN number
comparisons a deterministic unordered result.

RunLoop mode and one-shot timer durations now reject NaN and infinite values
before entering `std::chrono`; the CoreFoundation smoke covers both invalid
mode and timer inputs. Version-0 `CFRunLoopSource` create/context/order,
add/remove/contains, signal, validity, and invalidation entry points are now
implemented through the mode-tagged callback queue. `CFRunLoopTimer` also has
create/query/reschedule/invalidate and mode registration, with run-loop-thread
delivery and repeating cadence that skips missed intervals. The x64 Release
build passes. `CFRunLoopObserver` also exposes creation, selected activity-phase
callbacks, mode registration, and invalidation; one-shot observers invalidate
after their first matching callback. Guest fixture verification is still
absent. Timer tolerance, native input sources, remaining observer phases, and
full recursive run-loop semantics remain outside this adapter.

The Objective-C bridge now covers `objc_msgSendSuper` with a boolean argument
(`B@:B`) in addition to the existing direct-send path; the registry smoke
executes a Root-class super method to prove the argument promotion and return
value boundary. General variadic Objective-C dispatch and aggregate signatures
remain incomplete.

The same Super bridge now covers void integer and void int64 arguments
(`v@:i` and `v@:q`), with the smoke invoking both Root-class methods. This
extends fixed-arity ABI coverage only; it does not provide arbitrary variadic
or aggregate Objective-C dispatch.

The Super bridge now has separate ABI-safe typed entry points for the complete
currently supported scalar floating-point arities: `d@:`/`d@:d`/`d@:dd` and
`f@:`/`f@:f`/`f@:ff`. These return `double` or `float` directly instead of
forcing a floating-point result through the untyped `id objc_msgSendSuper`
signature; the Objective-C smoke exercises all six Root-class paths. This is
still a fixed-signature bridge, not general Apple variadic ABI support.

Unsigned integer Super dispatch now also has typed `Q@:`/`Q@:Q` and
`I@:`/`I@:I` entry points for 64-bit and 32-bit results. The smoke covers
zero- and one-argument Root-class methods; the untyped Super entry point is
not used for these scalar returns.

The integer Super family now also includes tested two-argument typed forms
`q@:qq`, `Q@:QQ`, and `I@:II`, all returning native scalar values directly.

The CGRect-like aggregate family now has typed Super entry points for zero- and
one-argument methods. They return `DarlingObjcRect` directly and are checked
field-by-field by the Objective-C smoke; arbitrary aggregate encodings remain
unsupported.

The same CGRect family also supports a typed void Super call carrying one
CGRect argument (`v@:{CGRect=...}`), with all four fields verified.

Object-returning Super dispatch now also has typed zero-, one-, and
two-object entry points for `@@:`, `@@:@`, and `@@:@@`. The smoke verifies
the returned object identity through the Root implementation.

Callback-block Super dispatch now has a typed `@@:@?` entry point. The smoke
passes a bridge block through the Root implementation and verifies identity;
full Apple block ABI and arbitrary block signatures remain outside scope.

Typed void Super dispatch now also covers one and two object arguments
(`v@:@` and `v@:@@`), with the smoke checking both received identities.

Void Super scalar dispatch now also covers one `double` or `float` argument
(`v@:d` and `v@:f`), with exact value checks in the Objective-C smoke.

The same void floating-point Super family now includes two-argument forms
`v@:dd` and `v@:ff`, verified through sum-producing fixture methods.

The normal typed `objc_msgSend` path now exposes the same four void floating
forms, so direct and Super dispatch share the tested `double`/`float` surface.

Direct typed void object dispatch now mirrors the Super forms `v@:@` and
`v@:@@`, with both received identities checked by the smoke.

Void callback-block dispatch now has typed direct and Super entry points for
`v@:@?`; the smoke verifies the same bridge block arrives in both methods.

Typed pointer Super dispatch now covers `^v@:` and `^v@:^v`, including
pointer return and argument propagation through the Root implementation.

The same typed Super surface now covers Boolean, signed 32-bit, and signed
64-bit results with zero- and one-argument forms (`B`, `i`, and `q`). The
Objective-C smoke verifies all six additional entry points.

At the historical validation snapshot, the Release Clang build passed 60/60
CTest entries, including the Mach-O printf bundle end-to-end test. The
configured suite has since grown to 78 entries; see the dated update at the
top of this file for current verification scope.

Without the optional Dynarmic backend, the x64 runner still rejects ARM64
execution. With Dynarmic configured, the separate ARM64 guest fixtures verify
selected entry, syscall, import, Objective-C, dyld, and framework paths; they do
not establish arbitrary ARM64 application support.
This is an execution-boundary test, not ARM64 runtime support; native ARM64
execution still requires an ARM64 Windows backend and a valid executable
fixture.

The primitive-matrix validator now provides a fail-closed documentation gate.
The current raw CSV contains 29 data rows, but six rows (5, 16, 17, 18, 20,
and 25) still contain unquoted commas and therefore do not satisfy the
nine-column schema. These rows require manual field quoting/normalization
before the matrix can be treated as machine-readable; no status or provenance
claim is derived from an invalid parse.

The current Clang recovery artifacts also pass the focused native checks
`wintosh_corefoundation_smoke.exe`, `wintosh_dyld_smoke.exe`, and
`wintosh_macho_exit_smoke.exe` with exit code 0. The last of these confirms the
controlled Darwin startup/exit fixture; it does not prove complete `libSystem`
initialization or arbitrary Apple process compatibility.

The adjacent host-runtime family was rechecked independently: the host API,
errno, atexit, and pthread synchronization smokes all exit successfully. This
confirms the individual Windows adapters and symbol surface, but not their
automatic ordering and state hand-off during a real Darwin `libSystem`
startup.

The Objective-C registry/runtime, CoreGraphics geometry/color, Mach ABI, and
combined runtime/Mach-IPC smoke executables also exit successfully in the
current recovery build. The runtime smoke prints one expected diagnostic when
an invalid task-port probe reaches `OpenProcess`; its test result remains
successful because the invalid-handle path is intentionally covered. These
results establish adapter-family coverage, not complete Objective-C ABI,
native Mach kernel semantics, or macOS framework compatibility.

The loader boundary was also rechecked: the Mach-O smoke passes metadata,
relocation, chained-fixup, ARM64 parsing, and deterministic ARM64 execution
rejection. The 32-bit graph fixture passes, while the native i386 entry and
dependent-bind execution fixtures explicitly report `SKIP_X64` on this x64
build; they are not counted as 32-bit execution evidence.

The CoreFoundation, Foundation type-encoding, preferences-domain, and
filesystem-prefix smokes also exit successfully. The filesystem fixture
reports expected `SKIP` results for unsupported reparse/symlink operations and
an access-denied hard-link probe; these are recorded as capability boundaries,
not silently treated as full POSIX filesystem parity.

The native `wintosh.exe` runner also responds to `--help` with the documented
Mach-O options and rejects a missing image with a deterministic nonzero error.
This confirms the CLI boundary and fail-closed diagnostics; it is not an
end-to-end proof for an arbitrary third-party macOS executable.

`wintosh.exe --diagnose-host` reports the current boundary directly:
x86_64 Mach-O execution is enabled, ARM64 is unavailable, i386 is
fail-closed on this build, the runtime scope is loader/bootstrap plus selected
host primitives, system frameworks are not bundled, and full macOS
compatibility is not claimed.

The public `--inspect` path was exercised against the checked-in
`wintosh-windows/fixtures/x86_64/darwin-start/darwin-start.macho` fixture and
reported its architecture, load segments, dependencies, and initializer
metadata with exit code 0. This validates inspection/discovery separately from
native guest execution.

A grouped regression run across twelve current host/runtime/Objective-C,
Foundation, CoreGraphics, Mach, dyld, and Darwin-startup executables completed
with zero failures. This is regression evidence for the implemented adapter
families; it does not change the documented compatibility boundaries above.

The bootstrap now invokes the existing process-wide `atexit`/`__cxa_atexit`
finalizer after a normal guest-entry return and before Mach-O terminators.
Immediate guest `_exit` remains outside this path. The Clang recovery build
was rebuilt successfully, and the atexit, dyld, and Darwin-exit smoke targets
all returned exit code 0 after this integration.

On 2026-10-12 those three focused targets were rebuilt and rerun from the
Windows Clang recovery build. `wintosh_atexit_smoke.exe`,
`wintosh_dyld_smoke.exe`, and `wintosh_macho_exit_smoke.exe` each returned
zero; the dyld output also recorded passing framework, bundle, rpath,
weak-bind, re-export, chained-fixup, lazy-bind, and dependent-entry checks.
The remaining Gate-1 proof is deliberately narrower and still missing: a
guest Mach-O entry must itself bind and call `_atexit` or `__cxa_atexit`, with
an observable callback during normal-return finalization. The current green
atexit test remains host-registry evidence, not that guest-side proof.

The Clang hello milestone was then rebuilt locally from a fresh Ninja
configuration with `clang-cl` and the Windows SDK tools. The generated
`hello.macho` passed `wintosh-windows/tests/hello_e2e.ps1`: it printed
`hello from guest` and returned 0 with no extra argument, then returned 7 with
one extra argument. The same result passed the registered
`wintosh_hello_e2e` CTest. This is the first local end-to-end proof of a
guest Mach-O entry using the Darwin-style `argc` register and bound `_puts` /
`_exit` exports; it is still x86_64-only and does not prove complete
`libSystem` initialization or arbitrary Apple-binary compatibility.

After building all test targets in the same fresh Clang/Ninja tree, the full
CTest suite completed with 63/63 tests passed in 30.85 seconds after adding
the C++ callback fixture. The suite includes
the ABI, dyld, Mach, Objective-C, Foundation/CoreGraphics, thread/TLV, printf
and hello end-to-end families. The result is a regression baseline for the
current implementation; it does not promote any of the eight porting gates to
complete status. The guest-side `atexit` registration/finalization fixture is
now covered by `wintosh_guest_atexit_e2e`; broader startup evidence remains.

The `_atexit` host export now resolves through a dedicated Clang `sysv_abi`
bridge instead of exposing the Windows-ABI implementation directly. The host
API smoke reports `DARWIN_ATEXIT_ABI_BRIDGE=PASS`; this validates the argument
transition and alias table alongside the guest callback/finalizer fixture.

The same separation now exists for `__cxa_atexit`: Darwin aliases resolve to
a SysV bridge, while the finalizer invokes registered C++ callbacks with the
guest callback convention. The focused regression set (`atexit`, host API,
hello E2E, guest-atexit E2E, and guest-cxa-atexit E2E) is now 5/5 passing.

The existing `wintosh_runner_env_smoke` also exercises a guest Mach-O call to
bound `_getenv` and passed in the 63-test suite. Its current launch mode is
the compatible synthetic-main ABI, so it proves the environment export and
guest return path, not yet `getenv` reached through the real Darwin initial
stack or complete `libSystem` startup.

The Windows Clang release workflow now runs all four focused Mach-O E2E
families: `hello`, `printf`, guest `atexit`, and guest `__cxa_atexit`. This
keeps the public CI gate aligned with the local 63-test evidence.

The `_getenv` export now also uses a dedicated SysV bridge, and the existing
guest environment smoke was updated to pass its argument in `rdi` with SysV
stack alignment. `wintosh_host_api_smoke` and `wintosh_runner_env_smoke` both
pass after this change. The host export smoke explicitly asserts that
`_getenv` and `getenv` resolve to the same non-null bridge and reports
`DARWIN_GETENV_ABI_BRIDGE=PASS`. A DarwinStart-specific `getenv` fixture still needs
to be added separately; this change fixes the ABI prerequisite without
claiming that full startup proof.

The first post-change full-suite run reported two unrelated existing smoke
failures (`corefoundation_smoke` and `signals_smoke`) while all new ABI and
Mach-O E2E tests passed. Both passed on immediate isolated rerun, and the
next complete run finished cleanly with 63/63 tests passed in 41.41 seconds.

The export-table batch now also includes `_qsort`/`qsort`. The implementation
invokes the comparator through the Darwin guest callback ABI, and
`wintosh_host_api_smoke` sorts five integers while checking both aliases;
the focused test passed after the change. This is host-level callback evidence,
not yet a Mach-O fixture with a guest-defined comparator.

The real `DarwinStart` entry path is now explicitly fail-closed under MSVC,
with the same clear `real Mach-O execution requires a Clang build with
System-V ABI support` error already used by the compatible-main path. The
Clang build remains the only build allowed to transfer into guest Darwin
startup code; synthetic fixtures may still exercise host-side components.


Gate 1 now also has an explicit `___error`/`__error` SysV bridge. The host
smoke calls the resolved function, writes errno value 73 through the returned
thread-local address, and reads it back successfully. This proves the errno
primitive and callback ABI, but not yet complete Darwin `libSystem`
initialization or a true crt1 startup fixture. The same test now performs the
roundtrip from a second thread and verifies distinct errno storage, providing
direct TLS-isolation evidence.

The native startup trampoline smoke now carries and dereferences real
`argv[0]` and `envp[0]` strings from a Darwin-shaped initial stack, in addition
to validating `argc`; the focused test passes. This remains a
trampoline/stack-contract proof only and is intentionally not counted as real
Mach-O DarwinStart execution.

The first direct executable DarwinStart fixture was also exercised with
`wintosh_macho_exit_smoke.exe --emit-darwin` followed by
`wintosh.exe --startup-abi darwin`. The trampoline reserves committed scratch
space below the initial stack, and `_exit` now uses the immediate, non-unwinding
bridge. The registered `wintosh_darwin_start_e2e` test covers the controlled
single-argument launch (`argc=1`, exit 1) when the current build is stable.
The intermittent host faults were traced to placing the initial Darwin stack
in a heap vector while guest code called back into Windows/SEH code. The
startup fixture now uses a bounded, explicitly checked buffer in the native
thread stack (512 words, with a 32-word call guard). After that change,
`wintosh_darwin_start_e2e` passed five consecutive isolated runs without an
exception. Guest pointer dereference through `argv`/`envp`, real `libSystem`
initialization, and full `envp`/TLS/errno ordering remain open.

The bootstrap now explicitly clears the thread-local Darwin `errno` slot
before Mach-O graph loading and entry initialization. This establishes the
first deterministic libSystem-state step; full libSystem startup ordering is
still not claimed.

The guest exception diagnostic now includes the faulting `RIP` and `RSP`.
The current failing sample reports a host-range `RIP` together with the
prepared guest stack pointer, which narrows the next investigation to the
SysV guest-to-host bridge/stack transition rather than Mach-O mapping or
dyld binding.

The termination export family now keeps Darwin `exit` and `_exit` separate:
both use SysV bridges, but only `exit` drains registered finalizers while
`_exit` transfers directly to the non-unwinding Windows termination primitive.
The focused ABI, exit, atexit, and hello tests pass after this split. The
DarwinStart test remains intermittently order-sensitive in the aggregate suite
and is not counted as a stable full-suite pass.

The Gate-4 Mach-O batch was rerun on 2026-10-13: the 32-bit entry fixture and
the main Mach-O metadata/mapping smoke both passed. The loader's ARM64
inspection/rebase coverage and explicit x86_64-host execution rejection remain
the supported boundary; no ARM64 instruction execution is claimed.

`wintosh_abi_bridge_smoke` now checks the resolved addresses of both symbols
against their dedicated bridge functions and requires them to differ. It
reports `ABI_BRIDGE_EXIT_SPLIT=PASS` alongside the aggregate and variadic ABI
checks.

The complete fixture-ladder subset was rerun on 2026-10-14: 6/6 CTest
entries passed, including source validation, `argv-env`, stack-protected
memory, guest comparator callbacks, file I/O, and the fail-closed crash
fixture. No Darwin-start `getenv` Mach-O fixture is claimed yet; that remains
a separate startup-ABI gap.
An isolated attempt to add such a fixture was deliberately removed after it
entered the Darwin transfer but faulted before producing a trustworthy
`envp` result. The failure is not counted as support: the existing fixture
still proves only the `argc` word, while the `argv`/`envp` pointer chain needs
a dedicated ABI-safe trampoline and explicit environment construction.
The follow-up diagnostic fixture attempted only a non-dereferencing load from
the expected first-`envp` slot (`[rsp+24]`) and faulted before reaching the
exit bridge. It was removed after verification; this narrows the issue to the
initial-stack/trampoline contract itself rather than `getenv` semantics.
`WINTOSH_TRACE_DARWIN_START=1` now reports the prepared stack base and the
calculated `argv`, `envp`, and Apple-parameter slot addresses without changing
the normal path. A second non-dereferencing guest probe was attempted with
the corrected branch encoding and still faulted, so it was also removed;
the instrumentation remains for the next controlled trampoline experiment.
The trace now also prints the first six stack words; a live run showed
`argc=1`, a non-null `argv[0]`, a null argv terminator, and a non-null first
`envp` pointer at the expected slot. The normal DarwinStart E2E remains green
when the diagnostic variable is unset. This moves the remaining fault
boundary into the hand-coded guest probe/call sequence rather than the C++
stack construction.
An explicitly committed `VirtualAlloc`-backed initial-stack experiment was
also rejected because it regressed even the verified `argc` entry; it was
removed, leaving the native-stack implementation as the only passing
DarwinStart path.

The MSVC boundary now has a dedicated `wintosh_darwin_start_msvc_fail_closed`
CTest. The guard runs at the CLI boundary, before the Windows SEH wrapper can
misreport an ABI mismatch as `DARLING_GUEST_EXCEPTION=0xC0000005`; the fresh
MSVC Release build passes this test and emits the explicit System-V/Clang
diagnostic. This proves rejection, not real Mach-O execution under MSVC.

The standalone Gate-2 bundle check was rerun on 2026-10-13: the registered
`wintosh_macho_printf_e2e` test passed and exercised both the repository-owned
minimal `.app` entry resolution and its framework-shaped lookup paths. This
remains synthetic bundle coverage; it does not claim that arbitrary Apple
framework binaries are present or executable.

The focused Gate-3 dyld batch was rerun on 2026-10-13 with five passing tests:
32-bit bind and graph parsing, the main dyld smoke, dynamic-loader behavior,
and initializer ordering. This is evidence for the implemented synthetic
families only; weak-binding edge cases, full re-export graphs, and complete
Apple initializer/Objective-C ordering remain partial.

The focused Gate-5 batch also passed on 2026-10-13: ABI bridge (including
variadic, aggregate, and the distinct `exit`/`_exit` paths), Objective-C
runtime, Objective-C exception, Objective-C block, and Mach-O printf E2E tests
all passed (5/5). This is synthetic x86_64 ABI evidence; complete Apple
Objective-C exception unwinding, all aggregate/variadic conventions, and
arbitrary compiler-generated Objective-C binaries remain outside the claim.

The focused Gate-7 batch passed on 2026-10-13: 17/17 Mach IPC, MIG,
trailer/ownership, thread, pthread/TLV, Objective-C-exception, and guest
crash-boundary tests. This proves the implemented local adapters and their
failure boundary; full cross-process Mach semantics, Darwin cancellation, and
exception unwinding remain outside the claim.

The Gate-8 inventory was rechecked on 2026-10-13: the provenance CSV contains
150 component records and the source-license inventory contains 22 records.
The repository keeps the Darling, WSL, and external-component notices plus
original synthetic fixture sources. Gate 8 remains partial because every
third-party component still requires its own redistribution review; no Apple
binary or Apple SDK is bundled or claimed as redistributable.

The focused Gate-6 family batch passed on 2026-10-13 (5/5): CoreFoundation,
CoreGraphics, Foundation, path, and preferences smoke tests. These results
cover the repository's Windows adapters and data/object primitives; they do
not represent complete Foundation, CoreGraphics, or AppKit compatibility.

The runtime research was consolidated in `docs/RESEARCH-RUNTIME-GAPS.md`.
It records the architectural comparison with Darling's loader/host-API
model and Apple's open-source `dyld` startup description. The fixture-ladder
results were independently rerun on 2026-10-14: source validation, argv/env,
stack-protected memory, guest `qsort` callback, file I/O, and the crash
boundary all passed. The `pthread-tlv` source remains syntax/host-TLV-only;
it is not yet claimed as a real Darwin TLS guest fixture.

The ARM64 boundary is explicit: the loader can inspect, map, rebase, and
exercise ARM64 Mach-O metadata in synthetic loader tests, but
`RequireX86Execution` rejects ARM64 entry transfer on an x86_64 Windows host
with a clear error. No ARM64 execution capability is claimed until a native
ARM64 Windows target and instruction-translation path are available.

The guest-side callback proof is now present. A new original synthetic
Mach-O fixture registers `_atexit` from its guest entry, returns normally, and
prints `guest atexit callback` from the guest callback during finalization.
The dedicated `wintosh_guest_atexit_e2e` CTest passed together with
`wintosh_hello_e2e` in the fresh Clang build. This closes the previously
missing guest-registration/finalizer evidence for this narrow path; Gate 1
remains partial because full `libSystem` startup ordering, TLS/errno setup,
and the complete Darwin initial stack contract are not yet implemented.

The focused loader follow-up was rerun on 2026-10-14: `wintosh_dyld_smoke`,
`wintosh_macho_printf_e2e`, and `wintosh_darwin_start_e2e` passed 3/3. This
confirms the current synthetic re-export/lazy-binding, minimal bundle-shaped
printf, and controlled startup paths together; it does not expand the claim
to arbitrary Apple `.app` bundles or complete Darwin startup.

The environment bridge now has an explicit precedence regression: the runner
environment smoke binds a launch-owned `envp`, verifies `getenv` and the
exported `environ` pointer observe `DARLING_RUNNER_ENV=launch-owned`, and then
continues with the child-process check. This proves the shared vector contract
for the host adapter; a guest Darwin-start `getenv` fixture is still required
before claiming the full initial-stack ABI.

The Gate-1 focused regression was rerun on 2026-10-14: errno, atexit,
pthread synchronization, the native startup trampoline, thread, TLV, guest
atexit, and guest `__cxa_atexit` passed 8/8. This strengthens the evidence for
the individual adapters and finalizer paths, but does not close Gate 1 because
the real Darwin initial-stack contract and automatic libSystem/TLS ordering
remain unproven.

The launch environment bridge was tightened on 2026-10-14. Before any
compatible or Darwin entry transfer, the runner now copies its launch-owned
`envp` into the exported Darwin `environ`/`NSGetEnviron` vector, instead of
leaving those exports tied only to the host process environment. The rebuilt
Clang target passed `wintosh_runner_env_smoke`, `wintosh_hello_e2e`, and
`wintosh_darwin_start_e2e` 3/3. This closes the pointer-ownership mismatch for
the supported launch path; it does not yet prove guest `getenv` through the
real Darwin initial-stack ABI.

The complete Clang CTest suite was rerun outside the broken MXC launcher on
2026-10-14 and passed 70/70 in 85.73 seconds. The two transient failures from
the preceding run were fixed: the Mach ABI child-process fixture no longer
depends on the optional `ping.exe` and the synchronization smoke now waits
robustly for waiter readiness. This is a full regression result for the
current implementation, not evidence that any of the eight compatibility
gates is complete.

The environment bridge is also fail-closed against host leakage: once a
launch vector is bound, a missing name returns `nullptr` instead of falling
back to the Windows process environment. `wintosh_runner_env_smoke` now
verifies launch-value precedence and missing-name isolation and passed after
the Clang rebuild.

The bootstrap ordering was tightened on 2026-10-14: the launch-owned Darwin
environment is now bound before dylib graph loading and provider/module
initializers, not only immediately before the main entry transfer. The focused
dyld, environment, guest-finalizer, and Darwin-start tests passed 5/5 after
the change. This proves the corrected host-side ordering boundary; complete
libSystem initialization and direct guest `getenv` from the Darwin initial
stack remain open.
### Vollsuite nach Bootstrap-Reihenfolge (2026-10-14)

Nach der Umstellung bindet `DarwinBootstrap::Run` die launch-eigene `environ`-Liste bereits vor dem Aufbau des dyld-Graphen und vor Provider-/Dylib-Initialisierern. Die vollständige Clang-Suite `build-windows-clang-final4` wurde danach erneut ausgeführt: **70/70 Tests bestanden**, Gesamtdauer 116,00 Sekunden. Damit ist eine Regression dieses Schritts ausgeschlossen. Dies schließt Gate 1 dennoch nicht vollständig: Die direkte Ausführung eines beliebigen Apple-Mach-O mit vollständiger Darwin/libSystem-Initialisierung, realen Frameworks und allen ABI-/TLS-/Exception-Fällen bleibt offen.
### Regression nach DarwinStart-Fixture-Rückbau (2026-10-14)

Das experimentelle direkte `argv/envp`-Fixture wurde wegen eines fehlerhaften kompakten Bind-Slot-Layouts nicht übernommen. Nach dem vollständigen Rückbau lief die komplette Clang-Suite erneut erfolgreich: **70/70 Tests bestanden**, Gesamtdauer 87,82 Sekunden. Der belastbare Stand bleibt damit unverändert: `argc` im Darwin-Startup ist end-to-end belegt; ein direkter `argv/envp`-Nachweis aus einem sauber getrennten Mach-O-Layout ist der nächste offene Unterpunkt.
### DarwinStart argv/env Fixture-Untersuchung (2026-10-14)

Ein zweiter Versuch mit getrennten Symtab-, Stringtab- und Bind-Bereichen wurde nicht in die Testsuite übernommen: Der aktuelle dyld-Bind-/Mapping-Vertrag löste den verschobenen Bind-Target als Nulladresse auf. Das Experiment wurde vollständig zurückgebaut. Die konkrete nächste Loader-Arbeit ist daher die explizite Prüfung und Dokumentation der Beziehung zwischen bind stream segment offset, segment file offset und Mapping-Adresse; erst danach wird der direkte `argv/envp`-Test erneut hinzugefügt.
### File-backed dyld-Bind-Invariante (2026-10-14)

Der normale und der Lazy-Bind-Pfad prüfen nun zusätzlich zur virtuellen Segmentgrenze, dass der Bind-Target vollständig im file-backed Teil des Segments liegt. Dadurch werden Bindings in reinem BSS/ungemapptem Segmentbereich deterministisch abgewiesen, statt einen ungültigen Funktionszeiger zu erzeugen. Der fokussierte Regressionlauf bestand mit 4/4 Tests: dyld smoke, printf E2E, hello E2E und DarwinStart E2E. Ein direkter `argv/envp`-DarwinStart-Nachweis bleibt weiterhin offen.
### Vollsuite nach file-backed Bind-Prüfung (2026-10-14)

Die vollständige Clang-Regression lief nach der neuen Bind-Invariante erfolgreich durch: **70/70 Tests bestanden**, Gesamtdauer 69,41 Sekunden. Damit sind keine Regressionen in dyld, Mach-O-E2E, DarwinStart, ABI-, Mach-, Objective-C- oder Fixture-Familien sichtbar. Die Prüfung beweist weiterhin keine vollständige Darwin-/macOS-Runtime; insbesondere bleiben direkter `argv/envp`-Startup-Nachweis, echte Framework-Bundles und die übrigen Gates offen.
### DarwinStart-Bind-Fixture: ULEB-Befund (2026-10-14)

Bei der Untersuchung wurde bestätigt, dass dyld-Segmentoffsets als ULEB128 gelesen werden: der Wert 128 muss als `0x80, 0x01` kodiert werden, nicht als einzelnes `0x80`. Das korrigierte direkte `argv/envp`-Fixture scheitert danach weiterhin im handcodierten Gast-Aufrufpfad und wurde deshalb nicht übernommen. Der stabile Stand bleibt bei den grünen 70 Tests; der direkte Stacknachweis bleibt offen.
### Direkter Trampolin-Stacknachweis (2026-10-14)

Der isolierte native Startup-Trampolin-Test `wintosh_startup_trampoline_smoke` validiert bereits `argc), `argv[0]), `argv[1]) und `envp[0]) aus dem übergebenen Darwin-Initialstack; Lauf: **1/1 bestanden**. Das ist ein belastbarer ABI-/Trampolinnachweis. Die zusätzliche Loader-E2E-Prüfung mit einem selbstgenerierten Mach-O bleibt separat offen, weil deren handcodierter Bind-/Gast-Aufrufpfad noch nicht stabil ist.
### Loader-DarwinStart argv/envp E2E (2026-10-14)

Das neue eigene Mach-O-Fixture `wintosh_darwin_start_argv_env_e2e` prüft im
echten DarwinStart-Einstieg `argc == 1`, den `argv`-Terminator an
`argv[1]` und einen nichtleeren `envp[0]`, bevor es über den gebundenen
`_exit`-Slot beendet. Der Test besteht end-to-end. Nach der Aufnahme ist die
vollständige Clang/Ninja-Suite auf **71/71 Tests** angewachsen und in 96,47
Sekunden vollständig durchgelaufen. Damit ist der direkte Loader-zu-Startup-
Stacktransfer für diesen x86_64-Ersatzfixture belegt; vollständige libSystem-
Initialisierung und reale Apple-Binaries bleiben ausdrücklich offen.
### Initializer-Environment-Regression (2026-10-14)

Nach der Erweiterung des synthetischen `__mod_init_func`-Fixtures auf
`getenv` innerhalb des Initializers lief die vollständige Clang/Ninja-Suite
erneut erfolgreich: **71/71 Tests bestanden**, Gesamtdauer 67,09 Sekunden.
Damit bleibt die Reihenfolgeprüfung regressionsfrei; sie belegt weiterhin
einen Wintosh-eigenen Initializer-/Environment-Vertrag und nicht die
vollständige Apple-`libSystem`-Implementierung.

### Darwin-Startup errno contract (2026-10-14)

Der Startup-Vertrag wurde um einen überprüfbaren errno-Schritt erweitert: Der
Test setzt den Darwin-errno vor `DarwinBootstrap::Run` bewusst auf 99, und der
gebundene Entry beobachtet anschließend 0. Der fokussierte
`wintosh_dyld_smoke` lief erfolgreich durch. Damit ist das Zurücksetzen des
thread-lokalen errno vor dem Entry abgesichert; vollständige libSystem-TLS-
und Prozessinitialisierung bleibt offen.

### Release architecture scope (2026-10-14)

Die Release-Matrix veröffentlicht bis zur Implementierung einer eigenen
32-Bit-Darwin-ABI nur noch Win64-MSVC und Win64-Clang. Win32 bleibt bewusst
aus dem Release entfernt; der vorhandene x86_64-only-Schutz verhindert, dass
ein scheinbar fertiges, aber ABI-inkompatibles 32-Bit-Paket entsteht.

Für den aktuellen Prerelease-Lauf wird zusätzlich nur das vollständig
verifizierte Clang-Win64-Paket veröffentlicht. Der MSVC-Win64-Job bleibt als
separater Entwicklungsjob vorgesehen, blockiert aber bis zur Behebung seiner
Broker-/Host-API-Abweichungen nicht länger den attestierten Clang-Release.

### Lazy-bind implementation boundary (2026-11-23)

The classic x86_64 bootstrap now leaves lazy actions and `__la_symbol_ptr`
slots unresolved for images without chained fixups. Active image sessions are
kept through initialization, entry, and termination. The binder uses the
image-cache pointer to disambiguate matching lazy offsets across images, and
returns zero for missing or ambiguous context. Exceptions are contained at the
C ABI boundary so they cannot unwind through the handwritten trampoline.
ARM64, 32-bit, chained-fixup, and dynamic-loader paths remain eager. Host x64
and ARM64 builds pass; this revision has not run the existing smoke tests or a
linker-produced macOS Mach-O fixture. The trampoline also lacks dyld's extended
XSAVE state preservation.

The x86_64 binder trampoline now preserves host-enabled extended processor state
with XSAVE/XRSTOR when CPUID and OSXSAVE permit it, and falls back to
FXSAVE/FXRSTOR otherwise. This revision compiled in the local x64 Clang build;
neither runtime branch has been exercised by a fixture.

Dynamic classic x86_64 images loaded through `dlopen` now retain registered
lazy-binding sessions until `dlclose`, including image initializers. This
supersedes the earlier eager-only note for that path. Runtime verification of
dynamic lazy calls and unload ordering remains open.

## Darwin_Computa credentials on WSL1, 2026-12-02

The WSL1 backend build now seeds Darwin mode's virtual process UID/GID to root
and makes `getuid`, `geteuid`, `getgid` and `getegid` read the same
`KProcess` fields used for Unix-socket peer credentials. The build-wrapper
patch is repeatable and repairs output from its earlier draft. A clean WSL1
rebuild completed, with x64 self-tests passing 234/234 and Darwin self-tests
12/12. The bounded launchd probe still reaches `/bin/launchctl bootstrap -S
System` but produces no service marker before timeout. This does not yet prove
that the DarlingServer credential check-in now succeeds or that system
services start; no GUI or Cocoa app has been verified.
