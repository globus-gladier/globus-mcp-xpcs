import logging
import traceback
from collections.abc import Callable
from functools import lru_cache
from typing import Annotated, Any, cast

import globus_sdk
from globus_compute_sdk import Executor
from mcp.server.fastmcp import Context
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.session import ServerSession
from pydantic import Field

from globus_mcp_xpcs import config
from globus_mcp_xpcs.context import GlobusContext
from globus_mcp_xpcs.services.compute.client import get_compute_client
from globus_mcp_xpcs.services.compute.schemas import (
    ComputeEndpointBasepath,
    ComputeEndpointInfo,
    ComputeEndpointMetadata,
    ComputeEndpointStatus,
    ComputeTask,
    ComputeTaskBatchProgress,
    TaskStatus,
)

log = logging.getLogger(__name__)

_RAW_STATUS_TO_TASK_STATUS = {
    "success": TaskStatus.SUCCEEDED,
    "failed": TaskStatus.FAILED,
}


def _normalize_task_status(raw_status: str) -> TaskStatus:
    return _RAW_STATUS_TO_TASK_STATUS.get(raw_status, TaskStatus.PENDING)


@lru_cache
def register_function(python_callable: Callable[..., Any], globus_compute_client: Any) -> str:
    """Register a Python function with Globus Compute, and cache the registration for future use.
    Functions are kept for the lifetime of the process.

    Args:
        python_callable: The Python function to register.
        globus_compute_client: An instance of the Globus Compute client.
    Returns:
        The uuid of the registered function.
    Raises:
        GlobusAPIError: If the function registration fails.
    """
    return cast(str, globus_compute_client.register_function(python_callable))


def globus_compute_get_task(
    task_id: Annotated[str, Field(description="ID of the task")],
    ctx: Context[ServerSession, GlobusContext],
) -> ComputeTask:
    """Get information about an individual Globus Compute task."""
    client = get_compute_client(ctx)
    try:
        task_data = client.get_task(task_id)
        log.debug("Task data for task_id %s: %s", task_id, task_data)
        return ComputeTask(
            task_id=task_id,
            status=_normalize_task_status(str(task_data.get("status", ""))),
            result=task_data.get("result"),
            exception=task_data.get("exception"),
        )
    except globus_sdk.GlobusAPIError as e:
        raise ToolError(f"Globus API Error: {e}") from e


def globus_compute_get_task_result(
    task_id: Annotated[str, Field(description="ID of the task")],
    ctx: Context[ServerSession, GlobusContext],
) -> Any:
    client = get_compute_client(ctx)
    try:
        task_result = client.get_result(task_id)
        exception = None
    except globus_sdk.GlobusAPIError as e:
        raise ToolError(f"Globus API Error: {e}") from e
    except Exception:
        exception = traceback.format_exc()
        task_result = None

    return ComputeTask(
        task_id=task_id,
        status=TaskStatus.FAILED if exception else TaskStatus.SUCCEEDED,
        result=task_result,
        exception=exception,
    )


def globus_compute_get_batch(
    batch_id: Annotated[str, Field(description="ID of the batch")],
    ctx: Context[ServerSession, GlobusContext],
) -> ComputeTaskBatchProgress:
    """Get information about a Globus Compute batch."""
    client = get_compute_client(ctx)

    try:
        with Executor(client=client, task_group_id=batch_id) as gce:
            futures = list(gce.reload_tasks())
            tasks = []
            for f in futures:
                future = cast(Any, f)
                if not future.done():
                    tasks.append(
                        ComputeTask(
                            task_id=str(future.task_id),
                            status=TaskStatus.PENDING,
                            result=None,
                            exception=None,
                        )
                    )
                    continue
                try:
                    task_result = f.result()
                    exception = None
                except Exception:
                    exception = traceback.format_exc()
                    task_result = None
                tasks.append(
                    ComputeTask(
                        task_id=str(future.task_id),
                        status=TaskStatus.FAILED if exception else TaskStatus.SUCCEEDED,
                        result=task_result,
                        exception=exception,
                    )
                )
            completed_tasks = sum(
                1 for t in tasks if t.status in {TaskStatus.SUCCEEDED, TaskStatus.FAILED}
            )
            return ComputeTaskBatchProgress(
                total_tasks=len(futures),
                completed_tasks=completed_tasks,
                pending_tasks=len(futures) - completed_tasks,
                tasks=tasks,
            )
    except globus_sdk.GlobusAPIError as e:
        raise ToolError(f"Globus API Error: {e}") from e


def globus_compute_list_endpoints() -> list[ComputeEndpointInfo]:
    """List the configured XPCS compute endpoints and their allowed
    filesystem paths/permissions."""
    return [
        ComputeEndpointInfo(
            uuid=ep["uuid"],
            display_name=ep["display_name"],
            description=ep["description"],
            allowed_basepaths=[
                ComputeEndpointBasepath(
                    path=bp["path"],
                    permissions=bp["permissions"],
                )
                for bp in ep.get("allowed_basepaths", [])
            ],
        )
        for ep in config.COMPUTE_ENDPOINTS
    ]


def globus_compute_get_endpoint_status(
    endpoint_id: Annotated[
        str,
        Field(min_length=1, description="Compute endpoint ID to check status for."),
    ],
    ctx: Context[ServerSession, GlobusContext],
) -> ComputeEndpointStatus:
    """Get live status details for a specific Globus Compute endpoint."""
    client = get_compute_client(ctx)

    try:
        status_res = client.get_endpoint_status(endpoint_id)
        return ComputeEndpointStatus(
            status=str(status_res.get("status", "")),
        )
    except globus_sdk.GlobusAPIError as e:
        raise ToolError(f"Failed to get endpoint status: {e}") from e


def globus_compute_get_endpoint_metadata(
    endpoint_id: Annotated[
        str,
        Field(min_length=1, description="Compute endpoint ID to fetch metadata for."),
    ],
    ctx: Context[ServerSession, GlobusContext],
) -> ComputeEndpointMetadata:
    """Get metadata for a specific Globus Compute endpoint."""
    client = get_compute_client(ctx)

    try:
        metadata_res = client.get_endpoint_metadata(endpoint_id)
        metadata = dict(cast(dict[str, Any], metadata_res))
        return ComputeEndpointMetadata(metadata=metadata)
    except globus_sdk.GlobusAPIError as e:
        raise ToolError(f"Failed to get endpoint metadata: {e}") from e


ALL_COMPUTE_TOOLS: list[Callable[..., Any]] = [
    globus_compute_get_task,
    globus_compute_get_task_result,
    globus_compute_list_endpoints,
    globus_compute_get_batch,
    globus_compute_get_endpoint_status,
    globus_compute_get_endpoint_metadata,
]
