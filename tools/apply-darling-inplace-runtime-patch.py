#!/usr/bin/env python3
"""Teach a disposable DarlingServer build to use WintOS's merged prefix in place."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-inplace-runtime-patch.py <DarlingServer-source>")

path = Path(sys.argv[1]) / "src" / "darlingserver.cpp"
source = path.read_text(encoding="utf-8")
if "WINTOSH_DARLING_INPLACE_MODE" in source:
    # Upgrade an already patched disposable checkout: earlier versions used a
    # plain fork for In-Place mode, which skipped Darwin_Computa's PID overlay.
    old = "if (wintoshInPlace || runMode == DarlingServer::RunMode::Mode::NonRoot) {\n\t\tlaunchdGlobalPID = fork();"
    new = "if (runMode == DarlingServer::RunMode::Mode::NonRoot && !wintoshInPlace) {\n\t\tlaunchdGlobalPID = fork();"
    if old in source:
        source = source.replace(old, new, 1)
        path.write_text(source, encoding="utf-8", newline="")
        print(f"DARLING_INPLACE_PID_NAMESPACE_PATCHED={path}")
    raise SystemExit(0)

replacements = [
    (
        "static DarlingServer::RunMode::Mode runMode = DarlingServer::RunMode::Mode::Root;",
        "static DarlingServer::RunMode::Mode runMode = DarlingServer::RunMode::Mode::Root;\nstatic bool wintoshInPlace = false; // WINTOSH_DARLING_INPLACE_MODE",
    ),
    (
        "\trunMode = DarlingServer::RunMode::detect(originalUID, originalGID);",
        "\trunMode = DarlingServer::RunMode::detect(originalUID, originalGID);\n\twintoshInPlace = testEnvVar(\"WINTOSH_DARLING_INPLACE\");",
    ),
    (
        "\t\tif (!DarlingServer::RunMode::resolveLibexecPath(runMode, getenv(\"DARLING_LIBEXEC_PATH\"), libexec, libexecError)) {",
        "\t\tif (wintoshInPlace) {\n\t\t\tlibexec = prefix;\n\t\t} else if (!DarlingServer::RunMode::resolveLibexecPath(runMode, getenv(\"DARLING_LIBEXEC_PATH\"), libexec, libexecError)) {",
    ),
    (
        "\tif (runMode != DarlingServer::RunMode::Mode::NonRoot)\n\t{\n\t\t// Since overlay cannot be mounted inside user namespaces",
        "\tif (runMode != DarlingServer::RunMode::Mode::NonRoot && !wintoshInPlace)\n\t{\n\t\t// Since overlay cannot be mounted inside user namespaces",
    ),
    (
        "\tif (runMode != DarlingServer::RunMode::Mode::NonRoot && !restoreProcMountPoint(prefixFd, userUID, userGID)) {",
        "\tif (!wintoshInPlace && runMode != DarlingServer::RunMode::Mode::NonRoot && !restoreProcMountPoint(prefixFd, userUID, userGID)) {",
    ),
    (
        "\tif (fsMode == FsMode::Overlayfs || fsMode == FsMode::FuseOverlayfs) {",
        "\tif (wintoshInPlace) {\n\t\tmergedFd = fcntl(prefixFd, F_DUPFD_CLOEXEC, 0);\n\t\tif (mergedFd < 0) {\n\t\t\tfprintf(stderr, \"Cannot reuse the in-place WintOS prefix: %s\\n\", strerror(errno));\n\t\t\texit(1);\n\t\t}\n\t} else if (fsMode == FsMode::Overlayfs || fsMode == FsMode::FuseOverlayfs) {",
    ),
    (
        "\tif (runMode == DarlingServer::RunMode::Mode::NonRoot) {\n\t\tlaunchdGlobalPID = fork();",
        "\tif (runMode == DarlingServer::RunMode::Mode::NonRoot && !wintoshInPlace) {\n\t\tlaunchdGlobalPID = fork();",
    ),
    (
        "\t\tif (runMode != DarlingServer::RunMode::Mode::NonRoot)\n\t\t{\n\t\t\tint procFd = openat(mergedFd, \"proc\"",
        "\t\tif (!wintoshInPlace && runMode != DarlingServer::RunMode::Mode::NonRoot)\n\t\t{\n\t\t\tint procFd = openat(mergedFd, \"proc\"",
    ),
]

for old, new in replacements:
    if old not in source:
        raise SystemExit(f"DarlingServer in-place patch anchor not found: {old[:90]!r}")
    source = source.replace(old, new, 1)

path.write_text(source, encoding="utf-8", newline="")
print(f"DARLING_INPLACE_RUNTIME_PATCHED={path}")
