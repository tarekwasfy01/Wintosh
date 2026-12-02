#!/usr/bin/env python3
"""Pass the executable script path correctly to a Linux shebang interpreter."""

import sys


if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-shebang-argv-patch.py <Darwin_Computa>/source/kernel/kprocess.cpp")

path = sys.argv[1]
with open(path, encoding="utf-8") as source_file:
    source = source_file.read()

marker = "// WINTOSH_DARWIN_SHEBANG_ARGV"
if marker not in source:
    anchor = '''    if (interpreter.length()) {
        args.insert(args.begin(), interpreterArgs.begin(), interpreterArgs.end());
        args.insert(args.begin(), interpreter);
        this->exe = interpreter;
'''
    replacement = '''    if (interpreter.length()) {
        // WINTOSH_DARWIN_SHEBANG_ARGV: Linux runs a script as
        //   interpreter [shebang-args] script-path original-argv[1...]
        // argv[0] supplied by the caller is replaced with the script path.
        // Keep it absolute so the interpreter can reopen scripts after exec.
        BString scriptPath = path.startsWith('/') ? path : Fs::getFullPath(currentDirectory, path);
        std::vector<BString> scriptArgs;
        scriptArgs.reserve(1 + interpreterArgs.size() + 1 + (args.empty() ? 0 : args.size() - 1));
        scriptArgs.push_back(interpreter);
        scriptArgs.insert(scriptArgs.end(), interpreterArgs.begin(), interpreterArgs.end());
        scriptArgs.push_back(scriptPath);
        if (!args.empty())
            scriptArgs.insert(scriptArgs.end(), args.begin() + 1, args.end());
        args.swap(scriptArgs);
        this->exe = interpreter;
'''
    if anchor not in source:
        raise SystemExit("Darwin_Computa shebang argv block not found; inspect source revision")
    source = source.replace(anchor, replacement, 1)

with open(path, "w", encoding="utf-8", newline="") as output:
    output.write(source)
