import logging
import random
from collections.abc import Callable
from typing import Annotated, Any

from mcp.server.fastmcp import Context
from mcp.server.session import ServerSession
from pydantic import Field

from globus_mcp_xpcs.context import GlobusContext
from globus_mcp_xpcs.services.compute.client import get_compute_client

log = logging.getLogger(__name__)


def add_numbers(x: int, y: int) -> int:
    """Add two numbers together."""
    return x + y


def diagnostics_run_simple_compute_function(
    ctx: Context[ServerSession, GlobusContext],
    endpoint_id: Annotated[
        str,
        Field(min_length=1, description="Compute endpoint ID to use"),
    ],
) -> dict[str, Any]:
    """
    Diagnostic tool to run a simple compute function that adds two numbers. This is a useful
    way to check the configuration of a given Compute Endpoint, and ensure there are no auth
    issues for the current configuration.

    Use the tutorial endpoint if no other endpoint is specified.

    The returned values for a, b, and expected sum should be compared against the results of
    the remote compute function, which needs to be checked with the task ID returned using the
    compute tool "globus_compute_get_task_status".

    """
    gcc = get_compute_client(ctx)
    func_id = gcc.register_function(add_numbers, description="Add two numbers together")
    a, b = random.randint(1, 100), random.randint(1, 100)
    log.debug(f"Running add_numbers({a}, {b}) on endpoint {endpoint_id}")
    task_id = gcc.run(a, b, endpoint_id=endpoint_id, function_id=func_id)
    log.debug(task_id)
    return {
        "a": a,
        "b": b,
        "expected_sum": a + b,
        "task_id": task_id,
    }


ALL_DIAGNOSTIC_TOOLS: list[Callable[..., Any]] = [
    diagnostics_run_simple_compute_function,
]
