"""Shared setup for the checks.

A block that still raises NotImplementedError makes its checks fail with one
clear line ("not implemented yet: <block>") instead of a long traceback.
"""
from __future__ import annotations

import socket
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


@pytest.hookimpl(wrapper=True)
def pytest_pyfunc_call(pyfuncitem):
    try:
        return (yield)
    except NotImplementedError as exc:
        message = f"not implemented yet: {exc or 'this block'}"
    pytest.fail(message, pytrace=False)


LOOPBACK = {None, "", "localhost", "127.0.0.1", "::1", "testserver"}


@pytest.fixture(autouse=True)
def no_network_outside_this_computer(monkeypatch):
    """Checks talk only to servers on this computer (the fake model server)."""
    real_getaddrinfo, real_connect = socket.getaddrinfo, socket.socket.connect

    def getaddrinfo(host, *args, **kwargs):
        if host not in LOOPBACK:
            raise OSError(f"the checks never use the network (tried to reach {host})")
        return real_getaddrinfo(host, *args, **kwargs)

    def connect(self, address):
        host = address[0] if isinstance(address, tuple) else address
        if host not in LOOPBACK:
            raise OSError(f"the checks never use the network (tried to reach {host})")
        return real_connect(self, address)

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket.socket, "connect", connect)
