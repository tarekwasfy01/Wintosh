#!/usr/bin/env python3
"""Add raw stderr RPC markers to a disposable DarlingServer source tree."""
import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-server-stderr-trace.py <DarlingServer-source>")
path = Path(sys.argv[1]) / "src" / "call.cpp"
source = path.read_text(encoding="utf-8")
anchor = "\tconst bool useLegacyRpcIds = legacyRpcMode && legacyRpcMode[0] && legacyRpcMode[0] != '0';\n"
replacement = anchor + "\tfprintf(stderr, \"WINTOSH_SERVER_RPC_IN wire=%u mapped=%u\\n\", static_cast<unsigned int>(wireCallNumber), static_cast<unsigned int>(header->number));\n\tfflush(stderr);\n"
if "WINTOSH_SERVER_RPC_IN" not in source:
    if anchor not in source:
        raise SystemExit("RPC input trace anchor not found")
    source = source.replace(anchor, replacement, 1)
validated = '''	if (requestMessage.uid() != serverUid) {
		throw std::runtime_error("System-reported message UID != darlingserver UID");
	}
'''
validated_new = validated + '''	fprintf(stderr, "WINTOSH_SERVER_RPC_VALIDATED id=%u uid=%u\\n", static_cast<unsigned int>(header->number), static_cast<unsigned int>(requestMessage.uid()));
	fflush(stderr);
'''
if "WINTOSH_SERVER_RPC_VALIDATED" not in source:
    if validated not in source:
        raise SystemExit("RPC validation trace anchor not found")
    source = source.replace(validated, validated_new, 1)
uid_anchor = "\tstatic const uid_t serverUid = getuid();\n"
uid_trace = uid_anchor + "\tfprintf(stderr, \"WINTOSH_SERVER_RPC_UID server=%u msg=%u host=%s\\n\", static_cast<unsigned int>(serverUid), static_cast<unsigned int>(requestMessage.uid()), getenv(\"WINTOSH_DARLING_PREFIX_OWNER_UID\") ? getenv(\"WINTOSH_DARLING_PREFIX_OWNER_UID\") : \"unset\");\n\tfflush(stderr);\n"
if "WINTOSH_SERVER_RPC_UID" not in source:
    if uid_anchor not in source:
        raise SystemExit("RPC UID trace anchor not found")
    source = source.replace(uid_anchor, uid_trace, 1)
process_anchor = "\t\t});\n\n\t\tif (!process) {"
process_new = "\t\t});\n\t\tfprintf(stderr, \"WINTOSH_SERVER_RPC_PROCESS id=%u\\n\", static_cast<unsigned int>(header->number));\n\t\tfflush(stderr);\n\n\t\tif (!process) {"
if "WINTOSH_SERVER_RPC_PROCESS" not in source:
    if process_anchor not in source:
        raise SystemExit("RPC process trace anchor not found")
    source = source.replace(process_anchor, process_new, 1)
thread_anchor = "\t\t});\n\n\t\tif (!thread) {"
thread_new = "\t\t});\n\t\tfprintf(stderr, \"WINTOSH_SERVER_RPC_THREAD id=%u\\n\", static_cast<unsigned int>(header->number));\n\t\tfflush(stderr);\n\n\t\tif (!thread) {"
if "WINTOSH_SERVER_RPC_THREAD" not in source:
    if thread_anchor not in source:
        raise SystemExit("RPC thread trace anchor not found")
    source = source.replace(thread_anchor, thread_new, 1)
anchor2 = "void DarlingServer::Call::sendReply(Message&& reply) {\n\tServer::sharedInstance().sendMessage(std::move(reply));"
replacement2 = "void DarlingServer::Call::sendReply(Message&& reply) {\n\tif (reply.data().size() >= sizeof(dserver_rpc_callhdr_t)) {\n\t\tauto* header = reinterpret_cast<dserver_rpc_callhdr_t*>(reply.data().data());\n\t\tfprintf(stderr, \"WINTOSH_SERVER_RPC_REPLY id=%u bytes=%zu\\n\", static_cast<unsigned int>(header->number), reply.data().size());\n\t\tfflush(stderr);\n\t}\n\tServer::sharedInstance().sendMessage(std::move(reply));"
if "WINTOSH_SERVER_RPC_REPLY" not in source:
    if anchor2 not in source:
        raise SystemExit("RPC reply trace anchor not found")
    source = source.replace(anchor2, replacement2, 1)
path.write_text(source, encoding="utf-8", newline="")
print(f"DARLINGSERVER_STDERR_TRACE_PATCHED={path}")
