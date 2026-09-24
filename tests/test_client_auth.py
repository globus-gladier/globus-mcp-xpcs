import pytest
from pytest import MonkeyPatch

from globus_mcp_xpcs.client_auth import (
    MCP_AUTH_TOKEN_ENV_VAR,
    StaticTokenVerifier,
    build_auth_settings,
    get_mcp_auth_token,
    is_mcp_auth_token_set,
)
from tests.utils import random_string


def test_get_mcp_auth_token(monkeypatch: MonkeyPatch):
    monkeypatch.delenv(MCP_AUTH_TOKEN_ENV_VAR, raising=False)
    assert get_mcp_auth_token() is None
    assert is_mcp_auth_token_set() is False

    token = random_string()
    monkeypatch.setenv(MCP_AUTH_TOKEN_ENV_VAR, token)
    assert get_mcp_auth_token() == token
    assert is_mcp_auth_token_set() is True


def test_static_token_verifier_missing_token(monkeypatch: MonkeyPatch):
    monkeypatch.delenv(MCP_AUTH_TOKEN_ENV_VAR, raising=False)
    with pytest.raises(ValueError, match=MCP_AUTH_TOKEN_ENV_VAR):
        StaticTokenVerifier()


@pytest.mark.asyncio
async def test_static_token_verifier_accepts_matching_token():
    token = random_string()
    verifier = StaticTokenVerifier(expected_token=token)

    result = await verifier.verify_token(token)

    assert result is not None
    assert result.token == token
    assert result.scopes == []


@pytest.mark.asyncio
async def test_static_token_verifier_rejects_mismatched_token():
    verifier = StaticTokenVerifier(expected_token=random_string())

    result = await verifier.verify_token(random_string())

    assert result is None


def test_build_auth_settings():
    settings = build_auth_settings("http://127.0.0.1:8000")

    assert str(settings.issuer_url) == "http://127.0.0.1:8000/"
    assert str(settings.resource_server_url) == "http://127.0.0.1:8000/"
