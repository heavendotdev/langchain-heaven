from unittest.mock import MagicMock

import pytest
from heaven import Heaven

from langchain_heaven import HeavenSandbox


def test_borrowed_computer_uses_id_and_preserves_exit_status():
    client = MagicMock(spec=Heaven)
    backend = HeavenSandbox(client=client, computer="owned-id")
    run = client.exec_stream.return_value.__enter__.return_value
    run.__iter__.return_value = [MagicMock(data=b"a"), MagicMock(data=b"b")]
    run.exit_code = 7
    result = backend.execute("exit 7", timeout=0)
    assert result.output == "ab"
    assert result.exit_code == 7
    client.exec_stream.assert_called_once_with("owned-id", "exit 7", timeout=3660)


def test_partial_transfers_and_invalid_paths():
    client = MagicMock()
    backend = HeavenSandbox(client=client, computer="id")
    client.files.download.side_effect = lambda _id, _path, out: out.write(b"\xff")
    result = backend.download_files(["relative", "/tmp/b"])
    assert [r.error for r in result] == ["invalid_path", None]
    assert result[1].content == b"\xff"
    assert backend.upload_files([("bad", b"")])[0].error == "invalid_path"


def test_cleanup_on_startup_failure():
    client = MagicMock()
    op = client.computers.create.return_value.operation
    op.computer_id = "owned-id"
    client.operations.wait.side_effect = [
        MagicMock(ok=False, message="failed"),
        MagicMock(ok=True),
    ]
    client.computers.delete.return_value.results = [MagicMock(error=None)]
    with (
        pytest.raises(RuntimeError, match="failed"),
        HeavenSandbox.create(client=client, pool="pool"),
    ):
        pytest.fail("should not enter")
    client.computers.delete.assert_called_once_with("owned-id")
