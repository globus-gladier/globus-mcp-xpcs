from unittest.mock import Mock, call, patch

from globus_mcp_xpcs.services.diagnostics.tools import (
    coin_flip_and_raise,
    diagnostics_run_batch_compute_functions,
    diagnostics_run_coin_flip_exception,
)


def test_diagnostics_run_batch_compute_functions(mock_ctx: Mock):
    mock_client = Mock()
    mock_batch = Mock()
    mock_client.create_batch.return_value = mock_batch
    mock_client.batch_run.return_value = {
        "tasks": {"function-1": ["task-1", "task-2", "task-3"]},
        "task_group_id": "group-1",
    }

    with (
        patch(
            "globus_mcp_xpcs.services.diagnostics.tools.get_compute_client",
            return_value=mock_client,
        ),
        patch(
            "globus_mcp_xpcs.services.diagnostics.tools.register_function",
            return_value="function-1",
        ),
        patch(
            "globus_mcp_xpcs.services.diagnostics.tools.random.randint",
            side_effect=[10, 20, 30, 40, 50, 60],
        ) as mock_randint,
    ):
        result = diagnostics_run_batch_compute_functions(
            ctx=mock_ctx,
            endpoint_id="endpoint-1",
            function_name="add_numbers",
            num_tasks=3,
        )

    assert result == {
        "task_ids": ["task-1", "task-2", "task-3"],
        "task_group_id": "group-1",
    }
    mock_client.create_batch.assert_called_once_with()
    mock_client.batch_run.assert_called_once_with("endpoint-1", mock_batch)
    assert mock_batch.add.call_count == 3
    mock_randint.assert_has_calls([call(1, 100)] * 6)
    assert mock_batch.add.call_args_list == [
        call("function-1", (10, 20), {}),
        call("function-1", (30, 40), {}),
        call("function-1", (50, 60), {}),
    ]


def test_diagnostics_run_batch_coin_flip(mock_ctx: Mock):
    mock_client = Mock()
    mock_batch = Mock()
    mock_client.create_batch.return_value = mock_batch
    mock_client.batch_run.return_value = {
        "tasks": {"function-1": ["task-1", "task-2"]},
        "task_group_id": "group-1",
    }

    with (
        patch(
            "globus_mcp_xpcs.services.diagnostics.tools.get_compute_client",
            return_value=mock_client,
        ),
        patch(
            "globus_mcp_xpcs.services.diagnostics.tools.register_function",
            return_value="function-1",
        ) as mock_register,
    ):
        result = diagnostics_run_batch_compute_functions(
            ctx=mock_ctx,
            endpoint_id="endpoint-1",
            function_name="coin_flip",
            num_tasks=2,
        )

    assert result == {"task_ids": ["task-1", "task-2"], "task_group_id": "group-1"}
    mock_register.assert_called_once_with(coin_flip_and_raise, mock_client)
    assert mock_batch.add.call_args_list == [
        call("function-1", (), {}),
        call("function-1", (), {}),
    ]


def test_coin_flip_and_raise():
    with patch(
        "globus_mcp_xpcs.services.diagnostics.tools.random.choice",
        return_value="heads",
    ):
        assert coin_flip_and_raise() == "heads"

    with (
        patch(
            "globus_mcp_xpcs.services.diagnostics.tools.random.choice",
            return_value="tails",
        ),
        __import__("pytest").raises(RuntimeError, match="landed tails"),
    ):
        coin_flip_and_raise()


def test_diagnostics_run_coin_flip_exception(mock_ctx: Mock):
    mock_client = Mock()
    mock_client.run.return_value = "task-1"

    with (
        patch(
            "globus_mcp_xpcs.services.diagnostics.tools.get_compute_client",
            return_value=mock_client,
        ),
        patch(
            "globus_mcp_xpcs.services.diagnostics.tools.register_function",
            return_value="function-1",
        ) as mock_register,
    ):
        result = diagnostics_run_coin_flip_exception(
            ctx=mock_ctx,
            endpoint_id="endpoint-1",
        )

    assert result == {"task_id": "task-1"}
    mock_register.assert_called_once_with(coin_flip_and_raise, mock_client)
    mock_client.run.assert_called_once_with(
        endpoint_id="endpoint-1",
        function_id="function-1",
    )
