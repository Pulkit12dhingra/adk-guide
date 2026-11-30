"""Credential-free smoke tests for the supported ADK environment."""

from google import genai
from google.adk.agents import Agent, LlmAgent, LoopAgent, ParallelAgent, SequentialAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import FunctionTool, google_search


def test_core_adk_symbols_are_importable() -> None:
    """Catch dependency or public-import regressions without making model calls."""
    assert all(
        symbol is not None
        for symbol in (
            Agent,
            LlmAgent,
            LoopAgent,
            ParallelAgent,
            SequentialAgent,
            Runner,
            InMemorySessionService,
            FunctionTool,
            google_search,
        )
    )


def test_google_genai_interactions_resource_is_available() -> None:
    """The supported Gen AI client exposes Interactions without a network request."""
    client = genai.Client(api_key="offline-placeholder")
    assert client.interactions is not None


def test_default_test_environment_blocks_network_access() -> None:
    """The autouse fixture rejects accidental live HTTP/socket calls."""
    import socket

    import pytest

    with pytest.raises(AssertionError, match="Network access is disabled"):
        socket.create_connection(("example.invalid", 443), timeout=0.1)
