# Security Policy

## Supported versions

Only the latest published release (image tags `latest` / `X.Y.Z`) is supported with security
fixes. There is no LTS branch.

## Reporting a vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities. Report privately via
[GitHub Security Advisories](https://github.com/L480/cookidough-mcp/security/advisories/new).

Expect an initial response within a few days.

## Threat model of a deployment

Anyone who can call this server can read and change the shopping list, meal plan, collections and
custom recipes of the configured Cookidoo account.

- **`COOKIDOUGH_EMAIL` / `COOKIDOUGH_PASSWORD` live in the container environment.** Keep them out
  of images, logs and version control, and use a password that is not used elsewhere.
- **`COOKIDOUGH_MCP_AUTH_TOKEN` is the only thing protecting the HTTP transport.** The server
  refuses to start in HTTP mode without at least 32 characters. It is compared in constant time
  and never logged.
- **Run it on a private network behind an MCP portal or reverse proxy.** Terminate TLS in front of
  it: the token is sent with every request. Set `COOKIDOUGH_MCP_ALLOWED_HOSTS` to the names
  clients use; other `Host` headers are rejected (DNS rebinding).
- **HTTP mode has no tools with host access.** `import_web_recipe` and `set_custom_recipe_image`
  take arbitrary URLs or local paths and exist only over stdio, where the client already runs on
  the same machine.
- **No persisted state by default.** Run with `--read-only --cap-drop=ALL --security-opt
  no-new-privileges`. `COOKIDOUGH_TOKEN_FILE` is optional and holds live credentials.
- **`GET /healthz` is unauthenticated** and returns only `ok`.
- **Recipe content is untrusted text** and can carry prompt injection for the connected LLM.
