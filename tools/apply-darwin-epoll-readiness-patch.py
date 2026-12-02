#!/usr/bin/env python3
"""Make KEPoll descriptors report and propagate readiness for poll/select."""
import sys

if len(sys.argv) != 3:
    raise SystemExit("usage: apply-darwin-epoll-readiness-patch.py <kepoll.h> <kepoll.cpp>")

header_path, source_path = sys.argv[1:]
header = open(header_path, encoding="utf-8").read()
source = open(source_path, encoding="utf-8").read()

if "// WINTOSH_EPOLL_READINESS" not in header:
    anchor = "        U32 fd;\n        U64 data;\n"
    replacement = (
        "        U32 fd;\n        U64 data;\n"
        "        // WINTOSH_EPOLL_READINESS: retain target lifetime for readiness links.\n"
        "        std::shared_ptr<KObject> watchedObject;\n"
    )
    if anchor not in header:
        raise SystemExit("KEPoll::Data fields not found")
    header = header.replace(anchor, replacement, 1)

if "// WINTOSH_EPOLL_READINESS" not in source:
    start = source.find("bool KEPoll::isOpen() {")
    end = source.find("U32 KEPoll::writeNative", start)
    if start < 0 or end < 0:
        raise SystemExit("KEPoll readiness methods not found")
    methods = """bool KEPoll::isOpen() {
    return true;
}

void KEPoll::waitForEvents(BOXEDWINE_CONDITION& parentCondition, U32 events) {
    // WINTOSH_EPOLL_READINESS: propagate poll/select waiters to watched fds.
    for (const auto& item : this->data) {
        Data* entry = item.value;
        if (!entry->watchedObject) continue;
        if ((events & K_POLLIN) && entry->armed) {
            U32 requested = entry->events & (K_POLLIN | K_POLLOUT | K_POLLPRI | K_POLLERR | K_POLLHUP);
            entry->watchedObject->waitForEvents(parentCondition, requested | K_POLLERR);
        } else {
            entry->watchedObject->waitForEvents(parentCondition, 0);
        }
    }
}

bool KEPoll::isReadReady() {
    for (const auto& item : this->data) {
        Data* entry = item.value;
        if (!entry->armed || !entry->watchedObject) continue;
        KObject* object = entry->watchedObject.get();
        U32 ready = 0;
        if (!object->isOpen()) ready |= K_POLLHUP;
        if ((entry->events & K_POLLPRI) && object->isPriorityReadReady()) ready |= K_POLLPRI;
        if ((entry->events & K_POLLIN) && object->isReadReady()) ready |= K_POLLIN;
        if ((entry->events & K_POLLOUT) && object->isWriteReady()) ready |= K_POLLOUT;
        U32 deliverable = (entry->events & 0x80000000u) ? (ready & ~entry->lastReported) : ready;
        if (deliverable) return true;
    }
    return false;
}

bool KEPoll::isWriteReady() {
    return false;
}

"""
    source = source[:start] + methods + source[end:]

    add_anchor = """            existing->armed = true;
            this->data.set(fd, existing);
            break;
"""
    add_replacement = """            existing->armed = true;
            existing->watchedObject = targetFD->kobject;
            this->data.set(fd, existing);
            break;
"""
    if add_anchor not in source:
        raise SystemExit("KEPoll add registration anchor not found")
    source = source.replace(add_anchor, add_replacement, 1)

    mod_anchor = """            existing->events = memory->readd(address);
            existing->data = memory->readq(address + 4);
            // MOD re-arms an EPOLLONESHOT registration and resets the edge state,
"""
    mod_replacement = """            existing->events = memory->readd(address);
            existing->data = memory->readq(address + 4);
            existing->watchedObject = targetFD->kobject;
            // MOD re-arms an EPOLLONESHOT registration and resets the edge state,
"""
    if mod_anchor not in source:
        raise SystemExit("KEPoll modify registration anchor not found")
    source = source.replace(mod_anchor, mod_replacement, 1)

with open(header_path, "w", encoding="utf-8", newline="") as f:
    f.write(header)
with open(source_path, "w", encoding="utf-8", newline="") as f:
    f.write(source)

edge_marker = "WINTOSH_EPOLL_EDGE_REARM"
if edge_marker not in source:
    old_edge = "U32 toReport = edge ? (data.revents & ~owner->lastReported) : data.revents;"
    new_edge = "// WINTOSH_EPOLL_EDGE_REARM: use the baseline refreshed by internal_poll.\n            U32 toReport = edge ? (data.revents & ~data.suppress) : data.revents;"
    if old_edge not in source:
        raise SystemExit("KEPoll edge-reporting anchor not found")
    source = source.replace(old_edge, new_edge, 1)

with open(source_path, "w", encoding="utf-8", newline="") as f:
    f.write(source)
