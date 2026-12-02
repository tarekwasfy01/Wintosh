#!/usr/bin/env python3
"""Keep Darwin guest UID/GID queries and AF_UNIX credentials coherent."""

from pathlib import Path
import sys


def replace_once(path: Path, old: str, new: str, marker: str) -> None:
    text = path.read_text(encoding="utf-8")
    if marker in text:
        return
    if old not in text:
        raise SystemExit(f"expected source anchor not found in {path}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="")


def repair_previous_output(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    old = "auto* process = cpu->thread->process;"
    if old in text:
        # KThread stores its process as std::shared_ptr<KProcess>.
        path.write_text(text.replace(old, "auto process = cpu->thread->process;", 1), encoding="utf-8", newline="")


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: apply-darwin-process-credentials-patch.py <Darwin_Computa-root>")
    root = Path(sys.argv[1])
    main_cpp = root / "source/sdl/main.cpp"
    syscall_cpp = root / "source/kernel/syscall64.cpp"

    replace_once(
        main_cpp,
        "    KSystem::darwinMode = true;   // Darling needs uid/gid 0 (darlingserver)\n",
        "    KSystem::darwinMode = true;   // Darling's server bootstrap expects root credentials.\n"
        "    // Seed the virtual process credentials too: AF_UNIX SCM_CREDENTIALS are\n"
        "    // generated from KProcess, so changing only getuid/getgid lies to the\n"
        "    // guest while the server receives the old non-root identity.\n"
        "    a.userId = a.groupId = a.effectiveUserId = a.effectiveGroupId = 0;\n",
        "// Seed the virtual process credentials too:",
    )

    replace_once(
        syscall_cpp,
        "        case X64_SYS_getuid:\n"
        "        case X64_SYS_geteuid:\n"
        "        case X64_SYS_getgid:\n"
        "        case X64_SYS_getegid:\n"
        "#ifdef BOXEDWINE_DARWIN\n"
        "            // Darling's darlingserver (the macOS \"kernel\" process) requires\n"
        "            // uid/gid 0 and exits otherwise. In Darwin mode report root.\n"
        "            if (KSystem::darwinMode) { ret = 0; break; }\n"
        "#endif\n"
        "            ret = 1000; // pretend uid/gid 1000\n"
        "            break;\n",
        "        case X64_SYS_getuid:\n"
        "        case X64_SYS_geteuid:\n"
        "        case X64_SYS_getgid:\n"
        "        case X64_SYS_getegid:\n"
        "#ifdef BOXEDWINE_DARWIN\n"
        "            // Return the same credentials that AF_UNIX peer credentials\n"
        "            // expose from KProcess; do not synthesize root independently.\n"
        "            if (KSystem::darwinMode && cpu->thread && cpu->thread->process) {\n"
        "                auto* process = cpu->thread->process;\n"
        "                if (nr == X64_SYS_getuid) ret = process->userId;\n"
        "                else if (nr == X64_SYS_geteuid) ret = process->effectiveUserId;\n"
        "                else if (nr == X64_SYS_getgid) ret = process->groupId;\n"
        "                else ret = process->effectiveGroupId;\n"
        "                break;\n"
        "            }\n"
        "#endif\n"
        "            ret = 1000; // pretend uid/gid 1000\n"
        "            break;\n",
        "// Return the same credentials that AF_UNIX peer credentials",
    )
    repair_previous_output(syscall_cpp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
