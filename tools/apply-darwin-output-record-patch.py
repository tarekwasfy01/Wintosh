import sys

p = sys.argv[1] if len(sys.argv) == 2 else "/home/tarek/Darwin_Computa/source/kernel/syscall64.cpp"
s=open(p).read()
old="""        klog_fmt("[guest fd=%llu pid=%u %s] %s", (unsigned long long)fd, (unsigned)wpid, wexe, (const char*)buffer.data());"""
new="""        if (getenv("WINTOSH_GUEST_OUTPUT_RECORDS")) {
            static const char hex[] = "0123456789abcdef";
            std::string encoded;
            encoded.resize((size_t)count * 2);
            for (size_t i = 0; i < (size_t)count; ++i) {
                encoded[i * 2] = hex[buffer[i] >> 4];
                encoded[i * 2 + 1] = hex[buffer[i] & 0x0f];
            }
            klog_fmt("WINTOSH_GUEST_OUTPUT fd=%llu pid=%u len=%llu hex=%s",
                     (unsigned long long)fd, (unsigned)wpid,
                     (unsigned long long)count, encoded.c_str());
        } else {
            klog_fmt("[guest fd=%llu pid=%u %s] %s", (unsigned long long)fd, (unsigned)wpid, wexe, (const char*)buffer.data());
        }"""
if new in s:
    raise SystemExit(0)
if old not in s:
    raise SystemExit("target logger line not found; inspect Darwin_Computa version")
open(p,"w").write(s.replace(old,new,1))
