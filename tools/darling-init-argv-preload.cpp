#define _GNU_SOURCE 1
#include <cerrno>
#include <cstdarg>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <unistd.h>

extern char** environ;

namespace {
bool decodeInitArgv(const char* encoded, std::vector<std::string>& args) {
    if (!encoded || !*encoded) return true;
    if (std::strlen(encoded) > 16000) return false;
    // Short strings use std::string's inline storage. Keep the vector stable
    // while decoding so those inline buffers do not move before execve copies
    // the argv strings into the new image.
    args.reserve(256);
    const char* cursor = encoded;
    size_t totalBytes = 0;
    while (*cursor) {
        if (args.size() >= 256) return false;
        char* end = nullptr;
        errno = 0;
        unsigned long byteLength = std::strtoul(cursor, &end, 10);
        if (errno || end == cursor || *end != ':' || byteLength > 8000) return false;
        cursor = end + 1;
        if (std::strlen(cursor) < byteLength * 2) return false;
        totalBytes += byteLength;
        if (totalBytes > 8000) return false;
        std::string arg;
        arg.reserve(byteLength);
        auto nibble = [](char ch) -> int {
            if (ch >= '0' && ch <= '9') return ch - '0';
            if (ch >= 'a' && ch <= 'f') return ch - 'a' + 10;
            if (ch >= 'A' && ch <= 'F') return ch - 'A' + 10;
            return -1;
        };
        for (unsigned long i = 0; i < byteLength; ++i) {
            int high = nibble(cursor[i * 2]);
            int low = nibble(cursor[i * 2 + 1]);
            if (high < 0 || low < 0 || (high == 0 && low == 0)) return false;
            arg.push_back(static_cast<char>((high << 4) | low));
        }
        cursor += byteLength * 2;
        args.push_back(std::move(arg));
    }
    return true;
}

bool isMldr(const char* path) {
    if (!path) return false;
    const char* base = std::strrchr(path, '/');
    return std::strcmp(base ? base + 1 : path, "mldr") == 0;
}
}

// darlingserver uses execl(mldr, ..., "vchroot", prefix, initPath, nullptr).
// Add the optional encoded init arguments only to that vchroot launch.
extern "C" int execl(const char* path, const char* arg0, ...) {
    std::vector<char*> argv;
    argv.push_back(const_cast<char*>(arg0));
    va_list ap;
    va_start(ap, arg0);
    const char* arg = nullptr;
    while ((arg = va_arg(ap, const char*)) != nullptr) argv.push_back(const_cast<char*>(arg));
    va_end(ap);

    if (isMldr(path)) {
        std::vector<std::string> extra;
        if (!decodeInitArgv(std::getenv("DSERVER_INIT_ARGV"), extra)) {
            errno = EINVAL;
            return -1;
        }
        for (auto& item : extra) argv.push_back(item.data());
    }
    argv.push_back(nullptr);
    return execve(path, argv.data(), environ);
}
