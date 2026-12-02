#!/usr/bin/env python3
"""Translate June 2026 Darling client RPC numbers to the current server ABI."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-legacy-rpc-ids-patch.py <DarlingServer-source>")

path = Path(sys.argv[1]) / "src" / "call.cpp"
source = path.read_text(encoding="utf-8")
source = source.replace("const uint32_t wireCallNumber = header->number;", "const auto wireCallNumber = header->number;")
if "WINTOSH_LEGACY_RPC_IDS" not in source:
    anchor = '''	dserver_rpc_callhdr_t* header = reinterpret_cast<dserver_rpc_callhdr_t*>(requestMessage.data().data());
	std::shared_ptr<Call> result = nullptr;'''
    replacement = '''	dserver_rpc_callhdr_t* header = reinterpret_cast<dserver_rpc_callhdr_t*>(requestMessage.data().data());
	const auto wireCallNumber = header->number;
	const char* legacyRpcMode = getenv("WINTOSH_DARLING_INPLACE");
	const bool useLegacyRpcIds = legacyRpcMode && legacyRpcMode[0] && legacyRpcMode[0] != '0';
	if (useLegacyRpcIds && wireCallNumber == dserver_callnum_set_thread_handles &&
		requestMessage.data().size() + sizeof(uint64_t) == sizeof(dserver_rpc_call_set_thread_handles_t)) {
		// WINTOSH_LEGACY_RPC_SET_THREAD_HANDLES: the old client has no cancel handle.
		requestMessage.data().resize(sizeof(dserver_rpc_call_set_thread_handles_t), 0);
		header = reinterpret_cast<dserver_rpc_callhdr_t*>(requestMessage.data().data());
	}
	// WINTOSH_RPC_WIRE_SHAPE: the packaged Darwin client and rebuilt server
	// can send either ABI. Match the payload size against generated current
	// call structs before translating the legacy number; this prevents a
	// current call 39 (header-only mach_reply_port) becoming legacy call 42
	// (mach_port_deallocate, which requires a body).
	auto rpcMessageSize = [](uint32_t number) -> size_t {
		switch (number) {
			#define CALL_CASE(_callName, _className) case dserver_callnum_##_callName: return sizeof(dserver_rpc_call_##_callName##_t);
			DSERVER_CONSTRUCT_CASES
			#undef CALL_CASE
			default: return 0;
		}
	};
	auto legacyCallNumber = [](uint32_t number) -> uint32_t {
		if (number == 31) return dserver_callnum_pthread_canceled;
		if (number == 32) return dserver_callnum_pthread_testcancel;
		if (number >= 33 && number <= 99) return number + 3;
		return number;
	};
	const auto translatedCallNumber = legacyCallNumber(wireCallNumber);
	const bool translateLegacyRpcIds = useLegacyRpcIds &&
		translatedCallNumber != wireCallNumber &&
		(requestMessage.data().size() != rpcMessageSize(wireCallNumber) ||
		 requestMessage.data().size() == rpcMessageSize(translatedCallNumber));
	if (translateLegacyRpcIds) header->number = translatedCallNumber;
	std::shared_ptr<Call> result = nullptr;'''
    if anchor not in source:
        raise SystemExit("DarlingServer call-header anchor not found")
    source = source.replace(anchor, replacement, 1)

if "WINTOSH_LEGACY_RPC_SET_THREAD_HANDLES" not in source:
    anchor = "\tconst bool useLegacyRpcIds = legacyRpcMode && legacyRpcMode[0] && legacyRpcMode[0] != '0';\n"
    replacement = anchor + '''\tif (useLegacyRpcIds && wireCallNumber == dserver_callnum_set_thread_handles &&
		requestMessage.data().size() + sizeof(uint64_t) == sizeof(dserver_rpc_call_set_thread_handles_t)) {
		// WINTOSH_LEGACY_RPC_SET_THREAD_HANDLES: the old client has no cancel handle.
		requestMessage.data().resize(sizeof(dserver_rpc_call_set_thread_handles_t), 0);
		header = reinterpret_cast<dserver_rpc_callhdr_t*>(requestMessage.data().data());
	}
'''
    if anchor not in source:
        raise SystemExit("DarlingServer legacy set-thread-handles anchor not found")
    source = source.replace(anchor, replacement, 1)

uid_anchor = '''	static const uid_t serverUid = getuid();

	if (requestMessage.uid() != serverUid) {
		throw std::runtime_error("System-reported message UID != darlingserver UID");
	}'''
uid_replacement = '''	static const uid_t serverUid = getuid();
	uid_t wintoshHostUid = serverUid;
	if (useLegacyRpcIds) {
		const char* hostUid = getenv("WINTOSH_DARLING_PREFIX_OWNER_UID");
		if (hostUid && *hostUid) wintoshHostUid = static_cast<uid_t>(strtoul(hostUid, nullptr, 10));
	}
	// WINTOSH_LEGACY_UID_BRIDGE: Boxedwine SCM_CREDENTIALS carries the
	// Darwin guest process UID (currently 1); the server runs as host UID 0.
	// This compatibility exception is active only for WintOS in-place mode.
	if (requestMessage.uid() != serverUid &&
		(!useLegacyRpcIds || (requestMessage.uid() != wintoshHostUid && requestMessage.uid() != 1))) {
		throw std::runtime_error("System-reported message UID != darlingserver, WSL host, or Darwin guest UID");
	}'''
if "WINTOSH_LEGACY_UID_BRIDGE" not in source:
    if uid_anchor not in source:
        raise SystemExit("DarlingServer peer-UID check anchor not found")
    source = source.replace(uid_anchor, uid_replacement, 1)

legacy_uid_old = '''	// WINTOSH_LEGACY_UID_BRIDGE: the transport reports WSL's host UID while
	// DarlingServer's emulated root context reports guest UID 0.
	if (requestMessage.uid() != serverUid &&
		(!useLegacyRpcIds || requestMessage.uid() != wintoshHostUid)) {
		throw std::runtime_error("System-reported message UID != darlingserver or WSL host UID");
	}'''
legacy_uid_new = '''	// WINTOSH_LEGACY_UID_BRIDGE: Boxedwine SCM_CREDENTIALS carries the
	// Darwin guest process UID (currently 1); the server runs as host UID 0.
	// This compatibility exception is active only for WintOS in-place mode.
	if (requestMessage.uid() != serverUid &&
		(!useLegacyRpcIds || (requestMessage.uid() != wintoshHostUid && requestMessage.uid() != 1))) {
		throw std::runtime_error("System-reported message UID != darlingserver, WSL host, or Darwin guest UID");
	}'''
if "requestMessage.uid() != wintoshHostUid && requestMessage.uid() != 1" not in source:
    if legacy_uid_old not in source:
        raise SystemExit("DarlingServer UID bridge is in an unexpected state")
    source = source.replace(legacy_uid_old, legacy_uid_new, 1)

# Upgrade an already-patched checkout as well as a fresh source tree.
old_rpc_map = '''	if (useLegacyRpcIds) {
		// WINTOSH_LEGACY_RPC_IDS: the June 2026 Darwin payload predates three
		// inserted RPCs (new IDs 31, 32, 35). Translate old IDs to the current
		// server dispatch table, then restore the wire ID for the reply.
		if (header->number == 31) header->number = dserver_callnum_pthread_canceled;
		else if (header->number == 32) header->number = dserver_callnum_pthread_testcancel;
		else if (header->number >= 33 && header->number <= 99)
			header->number = static_cast<decltype(header->number)>(header->number + 3);
	}'''
new_rpc_map = '''	// WINTOSH_RPC_WIRE_SHAPE: accept both packaged legacy and rebuilt current
	// client RPCs by matching each message size to its generated call struct.
	auto rpcMessageSize = [](uint32_t number) -> size_t {
		switch (number) {
			#define CALL_CASE(_callName, _className) case dserver_callnum_##_callName: return sizeof(dserver_rpc_call_##_callName##_t);
			DSERVER_CONSTRUCT_CASES
			#undef CALL_CASE
			default: return 0;
		}
	};
	auto legacyCallNumber = [](uint32_t number) -> uint32_t {
		if (number == 31) return dserver_callnum_pthread_canceled;
		if (number == 32) return dserver_callnum_pthread_testcancel;
		if (number >= 33 && number <= 99) return number + 3;
		return number;
	};
	const auto translatedCallNumber = legacyCallNumber(wireCallNumber);
	const bool translateLegacyRpcIds = useLegacyRpcIds && translatedCallNumber != wireCallNumber &&
		(requestMessage.data().size() != rpcMessageSize(wireCallNumber) ||
		 requestMessage.data().size() == rpcMessageSize(translatedCallNumber));
	if (translateLegacyRpcIds) header->number = static_cast<decltype(header->number)>(translatedCallNumber);'''
if "WINTOSH_RPC_WIRE_SHAPE" not in source:
    if old_rpc_map not in source:
        raise SystemExit("DarlingServer legacy RPC map is in an unexpected state")
    source = source.replace(old_rpc_map, new_rpc_map, 1)
source = source.replace("\tif (useLegacyRpcIds) {\n\t\theader->number = wireCallNumber;", "\tif (translateLegacyRpcIds) {\n\t\theader->number = wireCallNumber;")

restore_anchor = '''	#undef CALL_CASE

	if (thread) {'''
restore_replacement = '''	#undef CALL_CASE

	if (useLegacyRpcIds) {
		header->number = wireCallNumber;
		if (result) result->_header.number = wireCallNumber;
	}

	if (thread) {'''
if "header->number = wireCallNumber;" not in source:
    if restore_anchor not in source:
        raise SystemExit("DarlingServer call-header restore anchor not found")
    source = source.replace(restore_anchor, restore_replacement, 1)
path.write_text(source, encoding="utf-8", newline="")

# The generated wrappers normally hard-code the current call number into every
# reply.  For Darwin_Computa's older client ABI, that breaks traps whose
# handlers reply through Thread::syscallReturn(): their generated reply would
# carry the translated ID (e.g. 41) while the client is waiting for wire ID 38.
# Use the Call header, which callFromMessage restores to the original wire ID.
generator = path.parent.parent / "scripts" / "generate-rpc-wrappers.py"
generator_source = generator.read_text(encoding="utf-8")
if "replyStruct->header.number = _header.number;" not in generator_source:
    anchor = "replyStruct->header.number = dserver_callnum_{0};"
    if anchor not in generator_source:
        raise SystemExit("DarlingServer RPC generator reply-ID anchor not found")
    generator_source = generator_source.replace(anchor, "replyStruct->header.number = _header.number;", 1)
generator_source = generator_source.replace(" // WINTOSH_LEGACY_RPC_REPLY_ID", "")
if generator_source != generator.read_text(encoding="utf-8"):
    generator.write_text(generator_source, encoding="utf-8", newline="")

print(f"DARLING_LEGACY_RPC_IDS_PATCHED={path}")
print(f"DARLING_LEGACY_RPC_REPLY_ID_PATCHED={generator}")
