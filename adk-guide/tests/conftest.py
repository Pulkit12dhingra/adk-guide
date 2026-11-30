"""Global safety fixture: unit tests must not access the network."""

import socket

import pytest


@pytest.fixture(autouse=True)
def block_network_access(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail tests that attempt a socket connection instead of making a live call."""

    def reject_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("Network access is disabled in the default test suite")

    monkeypatch.setattr(socket.socket, "connect", reject_network)
    monkeypatch.setattr(socket, "create_connection", reject_network)
