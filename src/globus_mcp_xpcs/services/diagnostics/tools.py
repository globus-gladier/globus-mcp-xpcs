import logging
import random
from collections.abc import Callable
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import Context
from mcp.server.session import ServerSession
from pydantic import Field

from globus_mcp_xpcs.context import GlobusContext
from globus_mcp_xpcs.services.compute.client import get_compute_client
from globus_mcp_xpcs.services.compute.tools import register_function

log = logging.getLogger(__name__)


def add_numbers(x: int, y: int) -> int:
    """Add two numbers together."""
    return x + y


def coin_flip_and_raise() -> str:

    """Return heads or raise an exception when the coin lands tails."""
    import random
    result = random.choice(("heads", "tails"))
    if result == "tails":
        raise RuntimeError("Diagnostic coin flip landed tails")
    return result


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
        compute tools to inspect the returned task ID.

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


def diagnostics_run_batch_compute_functions(
    ctx: Context[ServerSession, GlobusContext],
    endpoint_id: Annotated[
        str,
        Field(min_length=1, description="Compute endpoint ID to use"),
    ],
    function_name: Annotated[
        Literal["add_numbers", "coin_flip"],
        Field(description="Diagnostic function to run in the batch"),
    ] = "add_numbers",
    num_tasks: Annotated[
        int,
        Field(ge=1, le=5, description="Number of compute tasks to submit"),
    ] = 3,
) -> dict[str, Any]:
    """Submit diagnostic compute tasks in one Globus Compute batch."""
    gcc = get_compute_client(ctx)
    diagnostic_function = add_numbers if function_name == "add_numbers" else coin_flip_and_raise
    function_id = register_function(diagnostic_function, gcc)
    batch = gcc.create_batch()

    for _ in range(num_tasks):
        if function_name == "add_numbers":
            args: tuple[int, int] | tuple[()] = (
                random.randint(1, 100),
                random.randint(1, 100),
            )
        else:
            args = ()
        batch.add(function_id, args, {})

    try:
        response = gcc.batch_run(endpoint_id, batch)
    except Exception as e:
        log.exception("Unexpected error during diagnostic batch submission")
        raise RuntimeError(f"Unexpected error during diagnostic batch submission: {e}") from e

    task_ids = response.get("tasks", {}).get(function_id)
    if not task_ids:
        raise RuntimeError(f"Failed to retrieve task IDs for function '{function_id}'")

    task_group_id = response.get("task_group_id")
    if not task_group_id:
        raise RuntimeError("Failed to retrieve task_group_id")

    return {
        "task_ids": task_ids,
        "task_group_id": task_group_id,
    }


def diagnostics_run_coin_flip_exception(
    ctx: Context[ServerSession, GlobusContext],
    endpoint_id: Annotated[
        str,
        Field(min_length=1, description="Compute endpoint ID to use"),
    ],
) -> dict[str, Any]:
    """Submit a compute function that randomly succeeds or raises an exception."""
    gcc = get_compute_client(ctx)
    function_id = register_function(coin_flip_and_raise, gcc)
    task_id = gcc.run(endpoint_id=endpoint_id, function_id=function_id)
    return {"task_id": task_id}


ALL_DIAGNOSTIC_TOOLS: list[Callable[..., Any]] = [
    diagnostics_run_simple_compute_function,
    diagnostics_run_batch_compute_functions,
    diagnostics_run_coin_flip_exception,
]
