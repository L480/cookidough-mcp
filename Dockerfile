# syntax=docker/dockerfile:1.7

FROM python:3.14-slim-trixie@sha256:f184ac0582d6fbb935f7398493e0e2dc0a378afb0ee0ce9fe9cf42529e419f76 AS build
COPY --from=ghcr.io/astral-sh/uv:0.12.23@sha256:61d393e44e249f2e4b526b6c7ddcecce245946826e608e11c93ad4f5bba55b21 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project
COPY . .
ARG VERSION=0.0.0
RUN --mount=type=cache,target=/root/.cache/uv \
    uv version --frozen "${VERSION}" \
    && uv sync --frozen --no-editable

FROM python:3.14-slim-trixie@sha256:f184ac0582d6fbb935f7398493e0e2dc0a378afb0ee0ce9fe9cf42529e419f76
# The upstream python image lags Debian security updates; pull them in at build time.
# hadolint ignore=DL3005
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*
RUN groupadd --system --gid 8765 cookidough \
    && useradd --system --uid 8765 --gid 8765 --no-create-home --home-dir /nonexistent \
        --shell /usr/sbin/nologin cookidough
COPY --from=build /app/.venv /app/.venv
# pip is not needed at runtime and its vendored libraries only trigger CVE findings.
RUN rm -rf /usr/local/lib/python3.*/site-packages/pip* \
    /usr/local/bin/pip* \
    /usr/local/lib/python3.*/ensurepip/_bundled
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    COOKIDOUGH_MCP_MODE=http \
    COOKIDOUGH_MCP_HOST=:: \
    COOKIDOUGH_MCP_PORT=8765
USER 8765:8765
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import os,urllib.request as r; r.urlopen('http://127.0.0.1:'+os.environ['COOKIDOUGH_MCP_PORT']+'/healthz', timeout=4)"]
ENTRYPOINT ["cookidough-mcp"]
