"""Tests for the authenticated HTTP app (fork addition)."""

from __future__ import annotations

import socket
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from pydantic import SecretStr
from starlette.testclient import TestClient

from cookidough_mcp import http_server
from cookidough_mcp.http_server import HOST_ACCESS_TOOLS, build_http_app, listen_socket
from cookidough_mcp.server import build_server
from cookidough_mcp.transport import HttpTransport, transport_from_settings

from .test_server import _EXPECTED_TOOL_NAMES

if TYPE_CHECKING:
    from collections.abc import Iterator

    from cookidough_mcp.config import Settings

_TOKEN = "t" * 32
_HEADERS = {
    "Authorization": f"Bearer {_TOKEN}",
    "Accept": "application/json, text/event-stream",
}


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    app = build_http_app(build_server(settings), _TOKEN, ["mcp.example:8765"])
    with TestClient(app, base_url="http://mcp.example:8765") as test_client:
        yield test_client


def _list_tools(client: TestClient, headers: dict[str, str]) -> Any:
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    return client.post("/mcp", json=body, headers=headers)


@pytest.mark.parametrize(
    "authorization", [None, "Bearer wrong", f"Bearer {_TOKEN}x", f"Basic {_TOKEN}", _TOKEN]
)
def test_rejects_missing_or_wrong_token(client: TestClient, authorization: str | None) -> None:
    headers = {k: v for k, v in _HEADERS.items() if k != "Authorization"}
    if authorization is not None:
        headers["Authorization"] = authorization
    response = _list_tools(client, headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_offers_every_tool_without_host_access(client: TestClient) -> None:
    # Repeated: the shared session has to survive the end of a request.
    for _ in range(2):
        response = _list_tools(client, _HEADERS)
        assert response.status_code == 200
        names = {tool["name"] for tool in response.json()["result"]["tools"]}
        assert names == _EXPECTED_TOOL_NAMES - set(HOST_ACCESS_TOOLS)


def test_rejects_unknown_host_header(client: TestClient) -> None:
    assert _list_tools(client, {**_HEADERS, "Host": "evil.example"}).status_code == 421


def test_health_needs_no_token(client: TestClient) -> None:
    response = client.get("/healthz")
    assert (response.status_code, response.text) == (200, "ok")


async def test_websocket_is_closed(settings: Settings) -> None:
    sent: list[Any] = []

    async def send(message: Any) -> None:
        sent.append(message)

    async def receive() -> Any:
        return {"type": "websocket.connect"}

    app = build_http_app(build_server(settings), _TOKEN)
    await app({"type": "websocket", "path": "/mcp", "headers": []}, receive, send)
    assert sent == [{"type": "websocket.close", "code": 1008}]


@pytest.mark.parametrize("token", ["", "short"])
def test_refuses_to_start_without_a_strong_token(settings: Settings, token: str) -> None:
    with pytest.raises(ValueError, match="COOKIDOUGH_MCP_AUTH_TOKEN"):
        build_http_app(build_server(settings), token)


def test_transport_passes_settings_to_the_server(settings: Settings) -> None:
    configured = settings.model_copy(
        update={
            "mcp_mode": "http",
            "mcp_auth_token": SecretStr(_TOKEN),
            "mcp_allowed_hosts": "a:1, b:2,",
        }
    )
    transport = transport_from_settings(configured)
    assert isinstance(transport, HttpTransport)
    assert transport.allowed_hosts == ("a:1", "b:2")
    with patch("cookidough_mcp.transport.serve") as serve:
        transport.run(build_server(configured))
    assert serve.call_args.args[1:] == (configured.mcp_host, configured.mcp_port)


@pytest.mark.parametrize(
    ("host", "family"), [("127.0.0.1", socket.AF_INET), ("::", socket.AF_INET6)]
)
def test_listen_socket_family(host: str, family: socket.AddressFamily) -> None:
    with listen_socket(host, 0) as sock:
        assert sock.family == family


def test_serve_runs_uvicorn_on_the_bound_socket(settings: Settings) -> None:
    app = build_http_app(build_server(settings), _TOKEN)
    with patch("cookidough_mcp.http_server.uvicorn.Server") as server:
        http_server.serve(app, "127.0.0.1", 0)
    (sock,) = server.return_value.run.call_args.kwargs["sockets"]
    sock.close()
