#!/usr/bin/env python3
"""Keep Linux monotonic clocks, timerfd deadlines, and Darwin timer RPCs aligned."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-timerfd-clock-patch.py <Darwin_Computa-root>")

root = Path(sys.argv[1])


def read(path: Path) -> tuple[str, str]:
    raw = path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    return raw.decode("utf-8").replace("\r\n", "\n"), eol


def write(path: Path, source: str, eol: str) -> None:
    path.write_bytes(source.replace("\n", eol).encode("utf-8"))


def replace_once(relative: str, marker: str, old: str, new: str) -> None:
    path = root / relative
    source, eol = read(path)
    if marker in source:
        return
    if old not in source:
        raise SystemExit(f"timerfd patch anchor not found in {relative}: {marker}")
    write(path, source.replace(old, new, 1), eol)


def replace_section(relative: str, start: str | tuple[str, ...], end: str, marker: str, new: str) -> None:
    path = root / relative
    source, eol = read(path)
    if marker in source:
        return
    starts = (start,) if isinstance(start, str) else start
    start_at = -1
    for candidate in starts:
        start_at = source.find(candidate)
        if start_at >= 0:
            break
    if start_at < 0:
        raise SystemExit(f"timerfd patch start not found in {relative}: {starts}")
    end_at = source.find(end, start_at + len(candidate))
    if end_at < 0:
        raise SystemExit(f"timerfd patch end not found in {relative}: {end}")
    current = source[start_at:end_at]
    if marker in current:
        return
    write(path, source[:start_at] + new + source[end_at:], eol)


# Linux CLOCK_MONOTONIC must not inherit gettimeofday's wall-clock epoch.
replace_once(
    "platform/linux/platform.cpp",
    "// WINTOSH_MONOTONIC_CLOCK: use the same host clock domain as timerfd.",
    "unsigned long long int Platform::getMicroCounter()\n{\n"
    "    return getSystemTimeAsMicroSeconds()-CounterStart;\n"
    "}",
    "unsigned long long int Platform::getMicroCounter()\n{\n"
    "    // WINTOSH_MONOTONIC_CLOCK: use the same host clock domain as timerfd.\n"
    "    struct timespec ts;\n"
    "    clock_gettime(CLOCK_MONOTONIC, &ts);\n"
    "    return (unsigned long long int)ts.tv_sec * 1000000ULL + (unsigned long long int)ts.tv_nsec / 1000ULL;\n"
    "}",
)
replace_once(
    "platform/linux/platform.cpp",
    "#include <time.h> // WINTOSH_MONOTONIC_CLOCK",
    "#include <sys/time.h>\n",
    "#include <sys/time.h>\n#include <time.h> // WINTOSH_MONOTONIC_CLOCK\n",
)

# The 64-bit Darwin_Computa runtime previously returned realtime for every clock id.
replace_section(
    "source/kernel/syscall64.cpp",
    ("static U64 sys_clock_gettime64(CPU64* cpu, U64 /*clk*/, U64 tsAddr) {",
     "static U64 sys_clock_gettime64(CPU64* cpu, U64 clk, U64 tsAddr) {"),
    "\n}\n\n// read/write/open/close",
    "WINTOSH_TIMERFD_CLOCK_DOMAIN",
    "static U64 sys_clock_gettime64(CPU64* cpu, U64 clk, U64 tsAddr) {\n"
    "    if (!tsAddr) return (U64)-K_EFAULT;\n"
    "    // WINTOSH_TIMERFD_CLOCK_DOMAIN\n"
    "    U64 us;\n"
    "    if (clk == 0 || clk == 5 || clk == 8 || clk == 11) { // REALTIME, COARSE, ALARM, TAI\n"
    "        us = KSystem::getSystemTimeAsMicroSeconds();\n"
    "    } else if (clk == 1 || clk == 2 || clk == 3 || clk == 4 || clk == 6 || clk == 7 || clk == 9) {\n"
    "        // Darwin's mach_absolute_time and timerfd(CLOCK_MONOTONIC) share this domain.\n"
    "        us = KSystem::getMicroCounter();\n"
    "    } else {\n"
    "        return (U64)-K_EINVAL;\n"
    "    }\n"
    "    cpu->memory->writeq(tsAddr, us / 1000000ULL);\n"
    "    cpu->memory->writeq(tsAddr + 8, (us % 1000000ULL) * 1000ULL);\n"
    "    return 0;",
)

# Give timerfd a clock-domain-aware timer object. CLOCK_REALTIME and
# CLOCK_MONOTONIC are the clocks used by Darling; reject clocks we cannot model.
replace_once(
    "include/ktimer.h",
    "U64 getClockNowMicroseconds() const; // WINTOSH_TIMERFD_CLOCK_DOMAIN",
    "    KTimer();\n",
    "    explicit KTimer(U32 clockId = 0);\n",
)
replace_once(
    "include/ktimer.h",
    "U64 getClockNowMicroseconds() const; // WINTOSH_TIMERFD_CLOCK_DOMAIN",
    "    U64 getMicroInterval() {\n",
    "    // WINTOSH_TIMERFD_CLOCK_DOMAIN: timer deadlines stay in their creation clock.\n"
    "    U64 getClockNowMicroseconds() const; // WINTOSH_TIMERFD_CLOCK_DOMAIN\n"
    "    U32 getClockId() const { return clockId; }\n"
    "\n"
    "    U64 getMicroInterval() {\n",
)
replace_once(
    "include/ktimer.h",
    "U32 clockId = 0; // WINTOSH_TIMERFD_CLOCK_DOMAIN",
    "    U64 microInterval = 0; // if 0 then the timer will only fire once\n",
    "    U32 clockId = 0; // WINTOSH_TIMERFD_CLOCK_DOMAIN\n"
    "    U64 microInterval = 0; // if 0 then the timer will only fire once\n",
)

replace_section(
    "source/kernel/ktimer.cpp",
    "bool KRunTimer::run() {",
    "\nKTimerCallback::~KTimerCallback()",
    "timer->getClockNowMicroseconds()",
    "bool KRunTimer::run() {\n"
    "    BOXEDWINE_CRITICAL_SECTION_WITH_CONDITION(timer->waitCond);\n"
    "    timer->numberOfExpirations++;\n"
    "    BOXEDWINE_CONDITION_SIGNAL_ALL(timer->waitCond);\n"
    "    if (!timer->microInterval) {\n"
    "        timer->microNextTimer = 0;\n"
    "        return true; // remove one-shot timer\n"
    "    }\n"
    "    U64 now = timer->getClockNowMicroseconds();\n"
    "    timer->microNextTimer = now + timer->microInterval;\n"
    "    this->millies = (U32)(timer->microInterval / 1000) + KSystem::getMilliesSinceStart();\n"
    "    return false; // keep timer going\n"
    "}\n",
)
replace_section(
    "source/kernel/ktimer.cpp",
    "KTimer::KTimer() : KObject(KTYPE_TIMER),",
    "\nKTimer::~KTimer()",
    "U64 KTimer::getClockNowMicroseconds() const",
    "KTimer::KTimer(U32 clockId) : KObject(KTYPE_TIMER), clockId(clockId), waitCond(std::make_shared<BoxedWineCondition>(B(\"KTimer::waitCond\"))), timer(this) {\n"
    "}\n"
    "\n"
    "U64 KTimer::getClockNowMicroseconds() const {\n"
    "    return clockId == 1 ? KSystem::getMicroCounter() : KSystem::getSystemTimeAsMicroSeconds();\n"
    "}\n",
)
replace_once(
    "source/kernel/ktimer.cpp",
    "numberOfExpirations = 0; // WINTOSH_TIMERFD_CLOCK_DOMAIN",
    "        *(U64*)buffer = numberOfExpirations;\n"
    "        return 8;\n",
    "        *(U64*)buffer = numberOfExpirations;\n"
    "        numberOfExpirations = 0; // WINTOSH_TIMERFD_CLOCK_DOMAIN: timerfd reads consume expirations\n"
    "        return 8;\n",
)
replace_section(
    "source/kernel/ktimer.cpp",
    "void KTimer::setTimes(U64 microInterval, U64 microNextTimer) {",
    "\n}",
    "if (!microNextTimer) { // WINTOSH_TIMERFD_SET_TIMES",
    "void KTimer::setTimes(U64 microInterval, U64 microNextTimer) {\n"
    "    BOXEDWINE_CRITICAL_SECTION_WITH_CONDITION(waitCond);\n"
    "    this->microInterval = microInterval;\n"
    "    this->microNextTimer = microNextTimer;\n"
    "    removeTimer(&timer);\n"
    "    if (!microNextTimer) { // WINTOSH_TIMERFD_SET_TIMES\n"
    "        return; // disarming does not create an expiration\n"
    "    }\n"
    "    U64 now = getClockNowMicroseconds();\n"
    "    S64 diff = (S64)microNextTimer - (S64)now;\n"
    "    if (diff <= 0) {\n"
    "        numberOfExpirations++;\n"
    "        this->microNextTimer = 0;\n"
    "        BOXEDWINE_CONDITION_SIGNAL_ALL(waitCond);\n"
    "        if (microInterval) {\n"
    "            this->microNextTimer = now + microInterval;\n"
    "            timer.millies = (U32)(microInterval / 1000) + KSystem::getMilliesSinceStart();\n"
    "            addTimer(&timer);\n"
    "        }\n"
    "    } else {\n"
    "        timer.millies = (U32)(diff / 1000) + KSystem::getMilliesSinceStart();\n"
    "        addTimer(&timer);\n"
    "    }\n",
)

# The first experimental patch run inserted a second trailing brace in an older
# source copy; normalize it here so this patch remains repeatable on both copies.
timer_path = root / "source/kernel/ktimer.cpp"
timer_source, timer_eol = read(timer_path)
if timer_source.endswith("\n}\n\n}"):
    write(timer_path, timer_source[:-3], timer_eol)

replace_section(
    "source/kernel/kprocess.cpp",
    "U32 KProcess::timerfd_create(U32 clockid, U32 flags) {",
    "\nuser_desc* KProcess::getLDT(",
    "std::make_shared<KTimer>(clockid)",
    "U32 KProcess::timerfd_create(U32 clockid, U32 flags) {\n"
    "    if ((clockid != 0 && clockid != 1) || (flags & ~(K_O_CLOEXEC | K_O_NONBLOCK))) {\n"
    "        return -K_EINVAL;\n"
    "    }\n"
    "    std::shared_ptr<KTimer> o = std::make_shared<KTimer>(clockid);\n"
    "    KFileDescriptorPtr fd = allocFileDescriptor(o, K_O_RDONLY, 0, -1, 0);\n"
    "    if (flags & K_O_CLOEXEC) fd->descriptorFlags |= FD_CLOEXEC;\n"
    "    if (flags & K_O_NONBLOCK) {\n"
    "        fd->accessFlags |= K_O_NONBLOCK;\n"
    "        o->setBlocking(false);\n"
    "    }\n"
    "    return fd->handle;\n"
    "}\n"
    "\n"
    "U32 KProcess::timerfd_settime(U32 fildes, U32 flags, U32 newValue, U32 oldValue) {\n"
    "    KFileDescriptorPtr fd = getFileDescriptor(fildes);\n"
    "    if (!fd) return -K_EBADF;\n"
    "    std::shared_ptr<KTimer> timer = std::dynamic_pointer_cast<KTimer>(fd->kobject);\n"
    "    if (!timer || (flags & ~1u)) return -K_EINVAL;\n"
    "    if (!newValue) return -K_EFAULT;\n"
    "    if (oldValue) {\n"
    "        U64 interval = timer->getMicroInterval();\n"
    "        U64 next = timer->getMicroNextTimer();\n"
    "        U64 now = timer->getClockNowMicroseconds();\n"
    "        S64 remaining = next ? (S64)next - (S64)now : 0;\n"
    "        if (remaining < 0) remaining = 0;\n"
    "        memory->writed(oldValue, (U32)(interval / 1000000));\n"
    "        memory->writed(oldValue + 4, (U32)((interval % 1000000) * 1000));\n"
    "        memory->writed(oldValue + 8, (U32)((U64)remaining / 1000000));\n"
    "        memory->writed(oldValue + 12, (U32)(((U64)remaining % 1000000) * 1000));\n"
    "    }\n"
    "    U64 interval = memory->readd(newValue) * 1000000ULL + memory->readd(newValue + 4) / 1000ULL;\n"
    "    U64 next = memory->readd(newValue + 8) * 1000000ULL + memory->readd(newValue + 12) / 1000ULL;\n"
    "    if (!(flags & 1) && next) next += timer->getClockNowMicroseconds();\n"
    "    timer->setTimes(interval, next);\n"
    "    return 0;\n"
    "}\n"
    "\n"
    "U32 KProcess::timerfd_gettime(U32 fildes, U32 value) {\n"
    "    KFileDescriptorPtr fd = getFileDescriptor(fildes);\n"
    "    if (!fd) return -K_EBADF;\n"
    "    std::shared_ptr<KTimer> timer = std::dynamic_pointer_cast<KTimer>(fd->kobject);\n"
    "    if (!timer) return -K_EINVAL;\n"
    "    if (!value) return -K_EFAULT;\n"
    "    U64 interval = timer->getMicroInterval();\n"
    "    U64 next = timer->getMicroNextTimer();\n"
    "    U64 now = timer->getClockNowMicroseconds();\n"
    "    S64 remaining = next ? (S64)next - (S64)now : 0;\n"
    "    if (remaining < 0) remaining = 0;\n"
    "    memory->writed(value, (U32)(interval / 1000000));\n"
    "    memory->writed(value + 4, (U32)((interval % 1000000) * 1000));\n"
    "    memory->writed(value + 8, (U32)((U64)remaining / 1000000));\n"
    "    memory->writed(value + 12, (U32)(((U64)remaining % 1000000) * 1000));\n"
    "    return 0;\n"
    "}\n",
)

replace_section(
    "source/kernel/syscall64.cpp",
    "        case X64_SYS_timerfd_create:",
    "        case X64_SYS_epoll_create:",
    "WINTOSH_TIMERFD_SYSCALLS",
    "        case X64_SYS_timerfd_create:\n"
    "            if (!cpu->thread || !cpu->thread->process) { ret = (U64)-K_ENOSYS; break; }\n"
    "            ret = (U64)(S64)(S32)cpu->thread->process->timerfd_create((U32)a1, (U32)a2);\n"
    "            break;\n"
    "        case X64_SYS_timerfd_settime: {\n"
    "            // WINTOSH_TIMERFD_SYSCALLS: preserve the timer's selected clock domain.\n"
    "            if (!cpu->thread || !cpu->thread->process) { ret = (U64)-K_ENOSYS; break; }\n"
    "            KFileDescriptorPtr fd = cpu->thread->process->getFileDescriptor((FD)(S32)a1);\n"
    "            if (!fd) { ret = (U64)-K_EBADF; break; }\n"
    "            std::shared_ptr<KTimer> timer = std::dynamic_pointer_cast<KTimer>(fd->kobject);\n"
    "            if (!timer) { ret = (U64)-K_EINVAL; break; }\n"
    "            if (!a3) { ret = (U64)-K_EFAULT; break; }\n"
    "            if ((a2 & ~1ULL) != 0) { ret = (U64)-K_EINVAL; break; }\n"
    "            if (a4) {\n"
    "                U64 interval = timer->getMicroInterval();\n"
    "                U64 next = timer->getMicroNextTimer();\n"
    "                U64 now = timer->getClockNowMicroseconds();\n"
    "                S64 remaining = next ? (S64)next - (S64)now : 0;\n"
    "                if (remaining < 0) remaining = 0;\n"
    "                cpu->memory->writeq(a4, interval / 1000000ULL);\n"
    "                cpu->memory->writeq(a4 + 8, (interval % 1000000ULL) * 1000ULL);\n"
    "                cpu->memory->writeq(a4 + 16, (U64)remaining / 1000000ULL);\n"
    "                cpu->memory->writeq(a4 + 24, ((U64)remaining % 1000000ULL) * 1000ULL);\n"
    "            }\n"
    "            U64 interval = cpu->memory->readq(a3) * 1000000ULL + cpu->memory->readq(a3 + 8) / 1000ULL;\n"
    "            U64 next = cpu->memory->readq(a3 + 16) * 1000000ULL + cpu->memory->readq(a3 + 24) / 1000ULL;\n"
    "            if (!(a2 & 1) && next) next += timer->getClockNowMicroseconds();\n"
    "            timer->setTimes(interval, next);\n"
    "            ret = 0;\n"
    "            break;\n"
    "        }\n"
    "        case X64_SYS_timerfd_gettime: {\n"
    "            if (!cpu->thread || !cpu->thread->process) { ret = (U64)-K_ENOSYS; break; }\n"
    "            KFileDescriptorPtr fd = cpu->thread->process->getFileDescriptor((FD)(S32)a1);\n"
    "            if (!fd) { ret = (U64)-K_EBADF; break; }\n"
    "            std::shared_ptr<KTimer> timer = std::dynamic_pointer_cast<KTimer>(fd->kobject);\n"
    "            if (!timer) { ret = (U64)-K_EINVAL; break; }\n"
    "            if (!a2) { ret = (U64)-K_EFAULT; break; }\n"
    "            U64 interval = timer->getMicroInterval();\n"
    "            U64 next = timer->getMicroNextTimer();\n"
    "            U64 now = timer->getClockNowMicroseconds();\n"
    "            S64 remaining = next ? (S64)next - (S64)now : 0;\n"
    "            if (remaining < 0) remaining = 0;\n"
    "            cpu->memory->writeq(a2, interval / 1000000ULL);\n"
    "            cpu->memory->writeq(a2 + 8, (interval % 1000000ULL) * 1000ULL);\n"
    "            cpu->memory->writeq(a2 + 16, (U64)remaining / 1000000ULL);\n"
    "            cpu->memory->writeq(a2 + 24, ((U64)remaining % 1000000ULL) * 1000ULL);\n"
    "            ret = 0;\n"
    "            break;\n"
    "        }\n",
)
