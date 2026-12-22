"""Authenticated streamable-HTTP app (fork addition).

Kept in its own module so upstream merges rarely touch it.
"""

from __future__ import annotations

import hmac
import socket
from typing import TYPE_CHECKING

import uvicorn
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import PlainTextResponse

if TYPE_CHECKING:
    from collections.abc import Sequence

    from mcp.server.mcpserver import MCPServer
    from starlette.types import ASGIApp, Receive, Scope, Send

MIN_TOKEN_LENGTH = 32
HEALTH_PATH = "/healthz"

# These fetch caller-supplied URLs or read local files. Over HTTP that would
# let a remote client reach the server's network and file system.
HOST_ACCESS_TOOLS = ("import_web_recipe", "set_custom_recipe_image")

_LOOPBACK_HOSTS = ("127.0.0.1:*", "localhost:*", "[::1]:*")


class BearerAuth:
    """ASGI middleware requiring a static bearer token on all but the health path."""

    def __init__(self, app: ASGIApp, token: str) -> None:
        self._app = app
        self._expected = f"Bearer {token}".encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self._app(scope, receive, send)
            return
        if scope["type"] != "http":
            await send({"type": "websocket.close", "code": 1008})
            return
        if scope["path"] == HEALTH_PATH:
            await PlainTextResponse("ok")(scope, receive, send)
            return
        given = dict(scope["headers"]).get(b"authorization", b"")
        if not hmac.compare_digest(given, self._expected):
            response = PlainTextResponse(
                "unauthorized", status_code=401, headers={"WWW-Authenticate": "Bearer"}
            )
            await response(scope, receive, send)
            return
        await self._app(scope, receive, send)


def build_http_app(mcp: MCPServer, token: str, allowed_hosts: Sequence[str] = ()) -> ASGIApp:
    """Wrap ``mcp`` for remote clients: bearer auth, Host check, no host-access tools."""
    if len(token) < MIN_TOKEN_LENGTH:
        raise ValueError(
            f"COOKIDOUGH_MCP_AUTH_TOKEN must have at least {MIN_TOKEN_LENGTH} characters "
            "in HTTP mode."
        )
    for name in HOST_ACCESS_TOOLS:
        mcp.remove_tool(name)
    app = mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=list(allowed_hosts or _LOOPBACK_HOSTS),
            allowed_origins=[],
        ),
    )
    return BearerAuth(app, token)


def listen_socket(host: str, port: int) -> socket.socket:
    """Bind ``host``; ``::`` also accepts IPv4 where the platform supports it."""
    if ":" in host:
        return socket.create_server(
            (host, port), family=socket.AF_INET6, dualstack_ipv6=socket.has_dualstack_ipv6()
        )
    return socket.create_server((host, port))


def serve(app: ASGIApp, host: str, port: int) -> None:
    config = uvicorn.Config(app, log_level="warning")
    uvicorn.Server(config).run(sockets=[listen_socket(host, port)])
