"""
Helpers for generating collision-resistant test data identifiers.
"""
from __future__ import annotations

import os
import re
import socket
import time
import uuid


def worker_tag() -> str:
    raw = os.getenv("PYTEST_XDIST_WORKER", "main")
    cleaned = re.sub(r"[^a-zA-Z0-9]", "", raw)
    return cleaned or "main"


def unique_suffix(length: int = 8) -> str:
    stamp = format(time.time_ns(), "x")[-8:]
    token = uuid.uuid4().hex[:length]
    return f"{worker_tag()}{stamp}{token}"


def numeric_suffix(length: int = 8) -> str:
    seed = f"{time.time_ns()}{os.getpid()}{uuid.uuid4().int}"
    return seed[-length:]


def unique_name(prefix: str) -> str:
    return f"{prefix}_{unique_suffix()}"


def unique_compact(prefix: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]", "", prefix)
    return f"{cleaned}{unique_suffix()}"


def unique_port(base: int = 30000, span: int = 20000) -> int:
    candidate = base + (int(time.time_ns()) + os.getpid() + int(uuid.uuid4().hex[:6], 16)) % span
    return min(candidate, 65535)


def reserve_unique_port(base: int = 30000, span: int = 20000, attempts: int = 20) -> int:
    for _ in range(attempts):
        port = unique_port(base=base, span=span)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return unique_port(base=base, span=span)
