import uuid
from unittest.mock import MagicMock, Mock, patch

import pytest
from globus_compute_sdk import Client
from globus_compute_sdk.serialize import JSONData, PureSourceTextInspect
from globus_sdk import GlobusAPIError
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from globus_mcp_xpcs.context import GlobusContext
from globus_mcp_xpcs.server import service_registry
from globus_mcp_xpcs.services.compute.client import get_compute_client
from globus_mcp_xpcs.services.compute.registry import register_compute
from globus_mcp_xpcs.services.compute.tools import (
    ALL_COMPUTE_TOOLS,
    globus_compute_get_endpoint_metadata,
    globus_compute_get_endpoint_status,
)


@pytest.fixture
def mock_client():
    with patch("globus_mcp_xpcs.services.compute.tools.get_compute_client") as mock_get_client:
        mc = Mock(spec=Client)
        mc.fx_serializer = Mock()
        mc._compute_web_client = Mock()
        mock_get_client.return_value = mc
        yield mc


def test_compute_in_service_registry():
    assert "compute" in service_registry
    assert service_registry["compute"] is register_compute


def test_register_compute():
    mcp = Mock(spec=FastMCP)
    register_compute(mcp)
    registered = [c[0][0] for c in mcp.add_tool.call_args_list]
    for tool in ALL_COMPUTE_TOOLS:
        assert tool in registered


def test_get_compute_client(mock_ctx: Mock):
    globus_ctx: GlobusContext = mock_ctx.request_context.lifespan_context
    assert globus_ctx.compute_client is None, "Ensure setup"

    client = get_compute_client(mock_ctx)
    assert globus_ctx.compute_client is client
    assert isinstance(client, Client)
    assert client.app is globus_ctx.app
    assert isinstance(client.fx_serializer.code_serializer, PureSourceTextInspect)
    assert isinstance(client.fx_serializer.data_serializer, JSONData)

    client_2 = get_compute_client(mock_ctx)
    assert client_2 is client, "Client should be cached"


def test_globus_compute_get_endpoint_status(mock_ctx: Mock, mock_client: Mock):
    endpoint_id = str(uuid.uuid4())
    status_data = {
        "endpoint_id": endpoint_id,
        "status": "online",
        "detail": "worker heartbeat healthy",
    }
    mock_client.get_endpoint_status.return_value = status_data

    res = globus_compute_get_endpoint_status(endpoint_id=endpoint_id, ctx=mock_ctx)

    mock_client.get_endpoint_status.assert_called_once_with(endpoint_id)
    assert res.status == "online"


def test_globus_compute_get_endpoint_status_api_error(mock_ctx: Mock, mock_client: Mock):
    endpoint_id = str(uuid.uuid4())
    mock_client.get_endpoint_status.side_effect = GlobusAPIError(r=MagicMock())

    with pytest.raises(ToolError, match="Failed to get endpoint status"):
        globus_compute_get_endpoint_status(endpoint_id=endpoint_id, ctx=mock_ctx)


def test_globus_compute_get_endpoint_metadata(mock_ctx: Mock, mock_client: Mock):
    endpoint_id = str(uuid.uuid4())
    metadata = {
        "display_name": "xpcs-endpoint",
        "public": False,
    }
    mock_client.get_endpoint_metadata.return_value = metadata

    res = globus_compute_get_endpoint_metadata(endpoint_id=endpoint_id, ctx=mock_ctx)

    mock_client.get_endpoint_metadata.assert_called_once_with(endpoint_id)
    assert res.metadata == metadata


def test_globus_compute_get_endpoint_metadata_api_error(mock_ctx: Mock, mock_client: Mock):
    endpoint_id = str(uuid.uuid4())
    mock_client.get_endpoint_metadata.side_effect = GlobusAPIError(r=MagicMock())

    with pytest.raises(ToolError, match="Failed to get endpoint metadata"):
        globus_compute_get_endpoint_metadata(endpoint_id=endpoint_id, ctx=mock_ctx)
