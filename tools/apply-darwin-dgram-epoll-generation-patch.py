#!/usr/bin/env python3
"""Make EPOLLET observe fresh AF_UNIX datagram arrivals under fast senders."""

import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("usage: apply-darwin-dgram-epoll-generation-patch.py <Darwin_Computa-root>")

root = Path(sys.argv[1])

def patch(relative, marker, old, new, already=None):
    path = root / relative
    source = path.read_text(encoding="utf-8")
    if marker not in source:
        if old not in source:
            if already is None or already not in source:
                raise SystemExit(f"generation patch anchor not found for {marker} in {path}")
            source = source.replace(already, already + f"            // {marker}: already-present generation baseline.\n", 1)
        else:
            source = source.replace(old, new, 1)
        path.write_text(source, encoding="utf-8", newline="")

patch(
    "include/kunixsocket.h",
    "WINTOSH_DGRAM_READ_GENERATION",
    "    size_t debugMsgsSize() { return msgs.size(); }\n",
    "    size_t debugMsgsSize() { return msgs.size(); }\n"
    "    // WINTOSH_DGRAM_READ_GENERATION: count empty-to-nonempty transitions.\n"
    "    U64 dgramReadGeneration() const { return dgramReadGenerationValue.load(std::memory_order_acquire); }\n",
)
patch(
    "include/kunixsocket.h",
    "WINTOSH_DGRAM_READ_GENERATION_FIELD",
    "    std::queue<std::shared_ptr<KSocketMsg> > msgs;\n",
    "    std::queue<std::shared_ptr<KSocketMsg> > msgs;\n"
    "    std::atomic<U64> dgramReadGenerationValue{0}; // WINTOSH_DGRAM_READ_GENERATION_FIELD\n",
)
patch(
    "source/kernel/kunixsocket.cpp",
    "WINTOSH_DGRAM_READ_GENERATION_INCREMENT",
    "        BOXEDWINE_CRITICAL_SECTION_WITH_CONDITION(dest->lockCond);\n"
    "        dest->msgs.push(msg);\n",
    "        BOXEDWINE_CRITICAL_SECTION_WITH_CONDITION(dest->lockCond);\n"
    "        // WINTOSH_DGRAM_READ_GENERATION_INCREMENT: preserve a fresh EPOLLET edge.\n"
    "        if (dest->msgs.empty()) {\n"
    "            dest->dgramReadGenerationValue.fetch_add(1, std::memory_order_release);\n"
    "        }\n"
    "        dest->msgs.push(msg);\n",
)
patch(
    "include/kpoll.h",
    "WINTOSH_POLL_EDGE_GENERATION",
    "    U32 suppress = 0;\n",
    "    U32 suppress = 0;\n"
    "    // WINTOSH_POLL_EDGE_GENERATION: datagram empty-to-nonempty sequence.\n"
    "    U64 edgeGeneration = 0;\n",
)
patch(
    "source/kernel/kepoll.cpp",
    "WINTOSH_EPOLL_CAPTURE_DGRAM_GENERATION",
    "        pollData.suppress = (next->events & K_EPOLLET) ? next->lastReported : 0;\n",
    "        pollData.suppress = (next->events & K_EPOLLET) ? next->lastReported : 0;\n"
    "        // WINTOSH_EPOLL_CAPTURE_DGRAM_GENERATION: snapshot this wait's edge generation.\n"
    "        if (auto socket = std::dynamic_pointer_cast<KUnixSocketObject>(next->watchedObject)) {\n"
    "            pollData.edgeGeneration = socket->dgramReadGeneration();\n"
    "        }\n",
)
patch(
    "source/kernel/kpoll.cpp",
    "WINTOSH_POLL_REFRESH_DGRAM_EDGE",
    "                if (fd) {\n"
    "                    if (!fd->kobject->isOpen()) {\n",
    "                if (fd) {\n"
    "                    // WINTOSH_POLL_REFRESH_DGRAM_EDGE: retain 0->1->0->1 transitions\n"
    "                    // that occur between readiness samples while POLLOUT stays set.\n"
    "                    if ((data->suppress & K_POLLIN) && fd->kobject->type == KTYPE_UNIX_SOCKET) {\n"
    "                        std::shared_ptr<KUnixSocketObject> socket = std::dynamic_pointer_cast<KUnixSocketObject>(fd->kobject);\n"
    "                        if (socket) {\n"
    "                            U64 generation = socket->dgramReadGeneration();\n"
    "                            if (generation != data->edgeGeneration) {\n"
    "                                data->suppress &= ~K_POLLIN;\n"
    "                                data->edgeGeneration = generation;\n"
    "                            }\n"
    "                        }\n"
    "                    }\n"
    "                    if (!fd->kobject->isOpen()) {\n",
)
patch(
    "include/kepoll.h",
    "WINTOSH_EPOLL_LAST_DGRAM_GENERATION",
    "        U32 lastReported = 0;\n",
    "        U32 lastReported = 0;\n"
    "        // WINTOSH_EPOLL_LAST_DGRAM_GENERATION: last delivered datagram edge.\n"
    "        U64 lastDgramGeneration = 0;\n",
)
patch(
    "source/kernel/kepoll.cpp",
    "WINTOSH_EPOLL_PERSIST_DGRAM_BASELINE",
    "            pollData.edgeGeneration = socket->dgramReadGeneration();\n",
    "            pollData.edgeGeneration = next->lastDgramGeneration;\n"
    "            // WINTOSH_EPOLL_PERSIST_DGRAM_BASELINE: compare with last delivery,\n"
    "            // not with a snapshot taken after a packet may already have arrived.\n",
)
patch(
    "source/kernel/kepoll.cpp",
    "WINTOSH_EPOLL_UPDATE_DGRAM_BASELINE",
    "            if (edge) {\n"
    "                owner->lastReported = data.revents;\n"
    "            }\n",
    "            if (edge) {\n"
    "                owner->lastReported = data.revents;\n"
    "                if (toReport & K_POLLIN) {\n"
    "                    if (auto socket = std::dynamic_pointer_cast<KUnixSocketObject>(owner->watchedObject)) {\n"
    "                        owner->lastDgramGeneration = socket->dgramReadGeneration();\n"
    "                    }\n"
    "                }\n"
    "            }\n"
    "            // WINTOSH_EPOLL_UPDATE_DGRAM_BASELINE: advance only after delivery.\n",
)
patch(
    "source/kernel/kepoll.cpp",
    "WINTOSH_EPOLL_INIT_DGRAM_BASELINE",
    "            existing->watchedObject = targetFD->kobject;\n"
    "            this->data.set(fd, existing);\n",
    "            existing->watchedObject = targetFD->kobject;\n"
    "            if (auto socket = std::dynamic_pointer_cast<KUnixSocketObject>(existing->watchedObject)) {\n"
    "                existing->lastDgramGeneration = socket->dgramReadGeneration();\n"
    "            }\n"
    "            this->data.set(fd, existing);\n",
    already=(
        "            if (auto socket = std::dynamic_pointer_cast<KUnixSocketObject>(existing->watchedObject)) {\n"
        "                existing->lastDgramGeneration = socket->dgramReadGeneration();\n"
        "            }\n"
    ),
)
patch(
    "source/kernel/kepoll.cpp",
    "WINTOSH_EPOLL_RESET_DGRAM_BASELINE",
    "            existing->watchedObject = targetFD->kobject;\n"
    "            // MOD re-arms an EPOLLONESHOT registration and resets the edge state,\n",
    "            existing->watchedObject = targetFD->kobject;\n"
    "            if (auto socket = std::dynamic_pointer_cast<KUnixSocketObject>(existing->watchedObject)) {\n"
    "                existing->lastDgramGeneration = socket->dgramReadGeneration();\n"
    "            }\n"
    "            // WINTOSH_EPOLL_RESET_DGRAM_BASELINE: reset on MOD rearm.\n"
    "            // MOD re-arms an EPOLLONESHOT registration and resets the edge state,\n",
)

print(f"DARWIN_DGRAM_EPOLL_GENERATION_PATCHED={root}")\n