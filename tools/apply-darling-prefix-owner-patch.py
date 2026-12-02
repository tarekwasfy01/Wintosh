#!/usr/bin/env python3
"""Allow a forwarded host UID to own the prefix in a disposable DarlingServer build."""

import re
import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-prefix-owner-patch.py <DarlingServer-source>")

path = Path(sys.argv[1]) / "src" / "prefix-setup.cpp"
source = path.read_text(encoding="utf-8")
marker = "WINTOSH_DARLING_PREFIX_OWNER_UID"
if marker in source and "WINTOSH_WORKDIR_OWNER_BRIDGE" in source and "WINTOSH_PRIVATE_OWNER_BRIDGE" in source:
    raise SystemExit(0)

anchor = re.compile(r"bool prefixDirAcceptable\(const struct stat& st, uid_t uid, gid_t gid\) \{\r?\n\s*if \(!S_ISDIR\(st\.st_mode\) \|\| st\.st_uid != uid\) \{\r?\n\s*return false;\r?\n\s*\}")
replacement = '''bool prefixDirAcceptable(const struct stat& st, uid_t uid, gid_t gid) {
	if (!S_ISDIR(st.st_mode)) {
		return false;
	}
	bool ownedByExpectedUser = st.st_uid == uid;
	if (!ownedByExpectedUser) {
		const char* hostUid = std::getenv("WINTOSH_DARLING_PREFIX_OWNER_UID");
		ownedByExpectedUser = hostUid && std::to_string(st.st_uid) == hostUid;
	}
	if (!ownedByExpectedUser) {
		return false;
	}'''
source, replacements = anchor.subn(replacement, source, count=1)
if replacements != 1:
    if marker not in source:
        raise SystemExit("prefix ownership check anchor not found")
work_anchor = '''bool workDirAcceptable(const struct stat& st, uid_t uid) {
	if (!S_ISDIR(st.st_mode)) {
		return false;
	}
	if (st.st_uid == uid) {
		return true;
	}
	return st.st_uid == 0 && !(st.st_mode & (S_IWGRP | S_IWOTH));
}'''
work_replacement = '''bool workDirAcceptable(const struct stat& st, uid_t uid) {
	if (!S_ISDIR(st.st_mode)) {
		return false;
	}
	// WINTOSH_WORKDIR_OWNER_BRIDGE: the host UID is accepted only when the
	// launcher explicitly forwards it, and writable-by-others is still rejected.
	bool ownerAccepted = st.st_uid == uid || st.st_uid == 0;
	if (!ownerAccepted) {
		const char* hostUid = std::getenv("WINTOSH_DARLING_PREFIX_OWNER_UID");
		ownerAccepted = hostUid && std::to_string(st.st_uid) == hostUid;
	}
	if (st.st_uid == uid) {
		return true;
	}
	return ownerAccepted && !(st.st_mode & (S_IWGRP | S_IWOTH));
}'''
if "WINTOSH_WORKDIR_OWNER_BRIDGE" not in source:
    if work_anchor not in source:
        raise SystemExit("work directory ownership check anchor not found")
    source = source.replace(work_anchor, work_replacement, 1)
private_anchor = '''bool privateRootDirAcceptable(const struct stat& st) {
	return S_ISDIR(st.st_mode) && st.st_uid == 0 && !(st.st_mode & (S_IRWXG | S_IRWXO));
}'''
private_replacement = '''bool privateRootDirAcceptable(const struct stat& st) {
	if (!S_ISDIR(st.st_mode) || (st.st_mode & (S_IRWXG | S_IRWXO))) {
		return false;
	}
	// WINTOSH_PRIVATE_OWNER_BRIDGE: the forwarded WSL owner substitutes for
	// host root only with the original private 0700 permission boundary intact.
	if (st.st_uid == 0) {
		return true;
	}
	const char* hostUid = std::getenv("WINTOSH_DARLING_PREFIX_OWNER_UID");
	return hostUid && std::to_string(st.st_uid) == hostUid;
}'''
if "WINTOSH_PRIVATE_OWNER_BRIDGE" not in source:
    if private_anchor not in source:
        raise SystemExit("private root ownership check anchor not found")
    source = source.replace(private_anchor, private_replacement, 1)
if "#include <cstdlib>" not in source or "#include <string>" not in source:
    include_anchor = "#include <"
    first = source.find(include_anchor)
    if first < 0:
        raise SystemExit("prefix setup include block not found")
    line_end = source.find("\n", first)
    additions = ""
    if "#include <cstdlib>" not in source:
        additions += "#include <cstdlib>\n"
    if "#include <string>" not in source:
        additions += "#include <string>\n"
    source = source[:line_end + 1] + additions + source[line_end + 1:]
path.write_text(source, encoding="utf-8", newline="")
print(f"DARLING_PREFIX_OWNER_PATCHED={path}")
