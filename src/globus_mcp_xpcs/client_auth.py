import hmac
import logging
import os

from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from pydantic import AnyHttpUrl

log = logging.getLogger(__name__)

MCP_AUTH_TOKEN_ENV_VAR = "MCP_AUTH_TOKEN"


def get_mcp_auth_token() -> str | None:
    """Read the operator-generated bearer secret (e.g. `openssl rand -hex 32`) that
    connecting MCP clients must present."""
    return os.getenv(MCP_AUTH_TOKEN_ENV_VAR)


def is_mcp_auth_token_set() -> bool:
    return bool(get_mcp_auth_token())


class StaticTokenVerifier(TokenVerifier):
    """Verifies bearer tokens against a single operator-generated secret instead of
    delegating to an external OAuth authorization server."""

    def __init__(self, expected_token: str | None = None) -> None:
        token = expected_token or get_mcp_auth_token()
        if not token:
            raise ValueError(
                f"{MCP_AUTH_TOKEN_ENV_VAR} must be set in the environment to require auth."
            )
        self._expected_token = token

    async def verify_token(self, token: str) -> AccessToken | None:
        # constant-time compare to avoid leaking the secret via timing
        if not hmac.compare_digest(token, self._expected_token):
            return None
        return AccessToken(token=token, client_id="mcp-shared-secret", scopes=[])


def build_auth_settings(resource_server_url: str) -> AuthSettings:
    """Build the minimal AuthSettings needed to require a bearer token, without
    registering this server as an OAuth resource server against a real issuer."""
    url = AnyHttpUrl(resource_server_url)
    return AuthSettings(
        issuer_url=url,
        resource_server_url=url,
    )
