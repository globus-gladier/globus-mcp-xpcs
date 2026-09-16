from mcp.server.fastmcp import FastMCP

from globus_mcp_xpcs.services.diagnostics.tools import ALL_DIAGNOSTIC_TOOLS


def register_diagnostic_tools(mcp: FastMCP) -> None:
    for tool in ALL_DIAGNOSTIC_TOOLS:
        mcp.add_tool(tool)
