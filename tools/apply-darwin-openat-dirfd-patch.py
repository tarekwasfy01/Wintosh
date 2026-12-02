#!/usr/bin/env python3
"""Resolve Darwin-mode x64 openat paths relative to a guest directory FD."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-openat-dirfd-patch.py <Darwin_Computa>/source/kernel/syscall64.cpp")

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
source = source.replace("ret = (U64)(S64)(S32)-translateErr(errno);", "ret = (U64)-K_EPERM;")
if "#include <sys/stat.h>" not in source:
    include_anchor = "#include <thread>"
    if include_anchor not in source:
        raise SystemExit("syscall64 include anchor not found")
    source = source.replace(include_anchor, "#ifndef BOXEDWINE_MSVC\n#include <sys/stat.h>\n#endif\n" + include_anchor, 1)
marker = "WINTOSH_OPENAT_DIRFD_PATCH"

anchor = '''    bool isAbs = (path[0] == '/');
    if (!isAbs && (S32)dirfd != K_AT_FDCWD) {
        klog_fmt("sys_openat64: relative path '%s' with dirfd=%d not yet supported",
                 path, (int)(S32)dirfd);
        return (U64)-2;
    }
    KFileDescriptorPtr result;
    U32 rc = process->openFile(process->currentDirectory, BString::copy(path),
                               (U32)flags, result);'''
replacement = '''    bool isAbs = (path[0] == '/');
    BString openBase = process->currentDirectory;
    if (!isAbs && (S32)dirfd != K_AT_FDCWD) {
        // WINTOSH_OPENAT_DIRFD_PATCH: openat resolves relative names from the
        // directory represented by dirfd. Reject invalid/non-directory FDs.
        KFileDescriptorPtr baseFd = process->getFileDescriptor((FD)(S32)dirfd);
        if (!baseFd || !baseFd->kobject || baseFd->kobject->type != KTYPE_FILE) {
            return (U64)-K_EBADF;
        }
        auto baseFile = std::static_pointer_cast<KFile>(baseFd->kobject);
        if (!baseFile->openFile || !baseFile->openFile->node || !baseFile->openFile->node->isDirectory()) {
            return (U64)-K_ENOTDIR;
        }
        openBase = baseFile->openFile->node->path;
        if (getenv("BW64_OPENAT_TRACE")) {
            klog_fmt("OPENAT_DIRFD pid=%d fd=%d base='%s' path='%s' full='%s'",
                     (int)process->id, (int)(S32)dirfd, openBase.c_str(), path,
                     Fs::getFullPath(openBase, BString::copy(path)).c_str());
        }
    }
    KFileDescriptorPtr result;
    U32 rc = process->openFile(openBase, BString::copy(path),
                               (U32)flags, result);'''
if marker not in source:
    if anchor not in source:
        raise SystemExit("openat64 relative-path anchor not found")
    source = source.replace(anchor, replacement, 1)

mkdir_anchor = '''            U64 pathArg = (nr == X64_SYS_mkdir) ? a1 : a2;
            char path[1024] = {0};
            cpu->memory->memcpyFromGuest(path, pathArg, sizeof(path) - 1);
            BString mkdirBase = cpu->thread->process->currentDirectory;
            if (nr == X64_SYS_mkdirat && path[0] != '/' && (S32)a1 != K_AT_FDCWD) {
                // WINTOSH_MKDIRAT_DIRFD_PATCH: resolve mkdirat relative to dirfd.
                KFileDescriptorPtr baseFd = cpu->thread->process->getFileDescriptor((FD)(S32)a1);
                if (!baseFd || !baseFd->kobject || baseFd->kobject->type != KTYPE_FILE) {
                    ret = (U64)-K_EBADF;
                    break;
                }
                auto baseFile = std::static_pointer_cast<KFile>(baseFd->kobject);
                if (!baseFile->openFile || !baseFile->openFile->node || !baseFile->openFile->node->isDirectory()) {
                    ret = (U64)-K_ENOTDIR;
                    break;
                }
                mkdirBase = baseFile->openFile->node->path;
            }
            BString full = Fs::getFullPath(mkdirBase, BString::copy(path));'''
mkdir_replacement = '''            U64 pathArg = (nr == X64_SYS_mkdir) ? a1 : a2;
            U64 modeArg = (nr == X64_SYS_mkdir) ? a2 : a3;
            char path[1024] = {0};
            cpu->memory->memcpyFromGuest(path, pathArg, sizeof(path) - 1);
            BString mkdirBase = cpu->thread->process->currentDirectory;
            if (nr == X64_SYS_mkdirat && path[0] != '/' && (S32)a1 != K_AT_FDCWD) {
                // WINTOSH_MKDIRAT_DIRFD_PATCH: resolve mkdirat relative to dirfd.
                KFileDescriptorPtr baseFd = cpu->thread->process->getFileDescriptor((FD)(S32)a1);
                if (!baseFd || !baseFd->kobject || baseFd->kobject->type != KTYPE_FILE) {
                    ret = (U64)-K_EBADF;
                    break;
                }
                auto baseFile = std::static_pointer_cast<KFile>(baseFd->kobject);
                if (!baseFile->openFile || !baseFile->openFile->node || !baseFile->openFile->node->isDirectory()) {
                    ret = (U64)-K_ENOTDIR;
                    break;
                }
                mkdirBase = baseFile->openFile->node->path;
            }
            BString full = Fs::getFullPath(mkdirBase, BString::copy(path));
            ret = (U64)(S64)(S32)cpu->thread->process->mkdir(full);
#ifndef BOXEDWINE_MSVC
            // WINTOSH_MKDIRAT_MODE_PATCH: Honor Unix modes for Darwin's private work dirs.
            if ((S32)ret == 0) {
                std::shared_ptr<FsNode> created = Fs::getNodeFromLocalPath(B(""), full, true);
                if (created && chmod(created->nativePath.c_str(), (mode_t)(modeArg & 07777)) != 0) {
                    ret = (U64)-K_EPERM;
                }
            }
#endif
            if (getenv("BW64_SYSTRACE")) {
                klog_fmt("sys_mkdir64: '%s' full='%s' -> %d", path, full.c_str(),
                         (int)(S32)ret);
            }
            break;'''
if "WINTOSH_MKDIRAT_MODE_PATCH" not in source:
    if mkdir_anchor not in source:
        raise SystemExit("mkdirat path-resolution anchor not found")
    source = source.replace(mkdir_anchor, mkdir_replacement, 1)

path.write_text(source, encoding="utf-8", newline="")
print(f"DARWIN_OPENAT_MKDIRAT_DIRFD_PATCHED={path}")
