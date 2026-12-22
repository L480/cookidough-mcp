"""Tests for the transport strategy selection."""

from __future__ import annotations

from unittest.mock import MagicMock

from pydantic import SecretStr

from cookidough_mcp.config import Settings, TransportMode
from cookidough_mcp.transport import (
    HttpTransport,
    StdioTransport,
    transport_from_settings,
)


def _make_settings(mode: TransportMode) -> Settings:
    return Settings(
        email="x@example.com",
        password=SecretStr("pw"),
        mcp_mode=mode,
        mcp_host="0.0.0.0",
        mcp_port=12345,
    )


def test_transport_factory_returns_stdio() -> None:
    transport = transport_from_settings(_make_settings(TransportMode.STDIO))
    assert isinstance(transport, StdioTransport)


def test_transport_factory_returns_http_with_settings() -> None:
    transport = transport_from_settings(_make_settings(TransportMode.HTTP))
    assert isinstance(transport, HttpTransport)
    assert transport.host == "0.0.0.0"
    assert transport.port == 12345


def test_stdio_transport_runs_the_server() -> None:
    mcp = MagicMock()
    StdioTransport().run(mcp)
    mcp.run.assert_called_once_with(transport="stdio")
