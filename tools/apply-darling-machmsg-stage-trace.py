#!/usr/bin/env python3
"""Instrument Darling's XNU Mach send/receive stages in an isolated tree."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-machmsg-stage-trace.py <DarlingServer-source>")

path = Path(sys.argv[1]) / "duct-tape" / "xnu" / "osfmk" / "ipc" / "mach_msg.c"
source = path.read_text(encoding="utf-8")
if "WINTOSH_MACHMSG_STAGE_TRACE" not in source:
    anchor = "#include <mach/mach_types.h>"
    if anchor not in source:
        raise SystemExit("mach_msg.c include anchor not found")
    source = source.replace(
        anchor,
        anchor + "\n\n/* WINTOSH_MACHMSG_STAGE_TRACE: diagnostic markers for the launchd probe. */\nextern long write(int, const void*, unsigned long);",
        1,
    )

    send_anchor = "\t\tKERNEL_DEBUG_CONSTANT(MACHDBG_CODE(DBG_MACH_IPC, MACH_IPC_KMSG_LINK) | DBG_FUNC_NONE,"
    # Emit a marker just before send; ipc_kmsg_get/copyin have already succeeded.
    if send_anchor not in source:
        raise SystemExit("mach_msg.c kmsg-send anchor not found")
    source = source.replace(
        send_anchor,
        "\t\tif (send_size == 40 && rcv_size == 320 && rcv_name == 1027) write(2, \"WINTOSH_MACHMSG_SEND_STAGE\\n\", sizeof(\"WINTOSH_MACHMSG_SEND_STAGE\\n\") - 1);\n" + send_anchor,
        1,
    )

    send_call = "\t\tmr = ipc_kmsg_send(kmsg, option, msg_timeout);"
    if send_call not in source:
        raise SystemExit("mach_msg.c ipc_kmsg_send anchor not found")
    source = source.replace(
        send_call,
        send_call + "\n\t\tif (send_size == 40 && rcv_size == 320 && rcv_name == 1027) write(2, \"WINTOSH_MACHMSG_SEND_RETURN\\n\", sizeof(\"WINTOSH_MACHMSG_SEND_RETURN\\n\") - 1);",
        1,
    )

    receive_call = "\t\tipc_mqueue_receive(mqueue, option, rcv_size, msg_timeout, THREAD_ABORTSAFE);"
    if receive_call not in source:
        raise SystemExit("mach_msg.c ipc_mqueue_receive anchor not found")
    source = source.replace(
        receive_call,
        "\t\tif (send_size == 40 && rcv_size == 320 && rcv_name == 1027) write(2, \"WINTOSH_MACHMSG_RECV_STAGE\\n\", sizeof(\"WINTOSH_MACHMSG_RECV_STAGE\\n\") - 1);\n" + receive_call + "\n\t\tif (send_size == 40 && rcv_size == 320 && rcv_name == 1027) write(2, \"WINTOSH_MACHMSG_RECV_RETURN\\n\", sizeof(\"WINTOSH_MACHMSG_RECV_RETURN\\n\") - 1);",
        1,
    )
    source = source.replace(
        "\tif (option & MACH_SEND_MSG) {\n\t\tipc_space_t space = current_space();",
        "\tif ((option & (MACH_SEND_MSG | MACH_RCV_MSG)) == (MACH_SEND_MSG | MACH_RCV_MSG) && send_size == 40 && rcv_size == 320 && rcv_name == 1027) write(2, \"WINTOSH_MACHMSG_ENTER\\n\", sizeof(\"WINTOSH_MACHMSG_ENTER\\n\") - 1);\n\tif (option & MACH_SEND_MSG) {\n\t\tipc_space_t space = current_space();",
        1,
    )

path.write_text(source, encoding="utf-8", newline="")
print(f"DARLING_MACHMSG_STAGE_TRACE_PATCHED={path}")
