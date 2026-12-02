#!/usr/bin/env python3
"""Allow DarlingServer's documented no-lifetime-pipe sentinel in disposable builds."""

import sys
from pathlib import Path


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darling-server-optional-lifetime-pipe-patch.py <DarlingServer-source>")

source = Path(sys.argv[1]) / "src" / "darlingserver.cpp"
text = source.read_text(encoding="utf-8")
old_parse = 'pipefd = parseNumericArgument("pipe fd", argv[4], 0, INT_MAX);'
new_parse = 'pipefd = parseNumericArgument("pipe fd", argv[4], -1, INT_MAX);'
old_ready = '\twrite(pipefd, ".", 1);\n\tclose(pipefd);'
new_ready = '\tif (pipefd >= 0) {\n\t\twrite(pipefd, ".", 1);\n\t\tclose(pipefd);\n\t}'

if old_parse in text:
    text = text.replace(old_parse, new_parse, 1)
elif new_parse not in text:
    raise SystemExit(f"Lifetime pipe argument parser changed in {source}")

if old_ready in text:
    text = text.replace(old_ready, new_ready, 1)
elif new_ready not in text:
    raise SystemExit(f"Lifetime pipe readiness notification changed in {source}")

source.write_text(text, encoding="utf-8", newline="")
print(f"DARLINGSERVER_OPTIONAL_LIFETIME_PIPE_PATCHED={source}")
