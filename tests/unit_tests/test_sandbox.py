from unittest.mock import MagicMock

import pytest
from heaven import HeavenError, Sandbox

from langchain_heaven import HeavenSandbox
from langchain_heaven.sandbox import _client_from_env


@pytest.mark.parametrize("key", [None, "", " \t "])
def test_provider_requires_key_before_constructing_client(monkeypatch, key):
    if key is None:
        monkeypatch.delenv("HEAVEN_API_KEY", raising=False)
    else:
        monkeypatch.setenv("HEAVEN_API_KEY", key)
    constructor = MagicMock()
    monkeypatch.setattr("langchain_heaven.sandbox.Heaven", constructor)
    with pytest.raises(ValueError, match="HEAVEN_API_KEY"):
        _client_from_env()
    constructor.assert_not_called()


def test_provider_passes_key_explicitly(monkeypatch):
    monkeypatch.setenv("HEAVEN_API_KEY", "test")
    constructor = MagicMock()
    monkeypatch.setattr("langchain_heaven.sandbox.Heaven", constructor)
    assert _client_from_env() is constructor.return_value
    constructor.assert_called_once_with(api_key="test")


def running():
    box = MagicMock(spec=Sandbox, id="owned-id", state="running")
    box.__enter__.return_value = box
    return box


def test_borrowed_sandbox_uses_id_and_preserves_exit_status():
    box = running()
    backend = HeavenSandbox(sandbox=box)
    box.exec.return_value = MagicMock(stdout="ab", exit_code=7, truncated=False)
    result = backend.execute("exit 7", timeout=0)
    assert backend.id == "owned-id"
    assert result.output == "ab"
    assert result.exit_code == 7
    assert not result.truncated
    box.exec.assert_called_once_with("exec 2>&1\nexit 7", timeout=3660)
    box.delete.assert_not_called()


def test_guest_deadline_and_retained_output():
    box = running()
    box.exec.return_value = MagicMock(stdout="log", exit_code=124, truncated=True)
    result = HeavenSandbox(sandbox=box).execute("sleep 9", timeout=4)
    box.exec.assert_called_once_with(
        "exec 2>&1\ntimeout -k 1s 4s sh -c 'sleep 9'", timeout=9
    )
    assert result.truncated and result.exit_code == 124


def test_partial_transfers_and_invalid_paths():
    box = running()
    backend = HeavenSandbox(sandbox=box)
    box.read_file.side_effect = [
        HeavenError("refused", code="file_refused"),
        b"\xff",
    ]
    box.exec.return_value = MagicMock(exit_code=3)
    result = backend.download_files(["relative", "/work/missing", "/work/b"])
    assert [r.error for r in result] == ["invalid_path", "file_not_found", None]
    assert result[2].content == b"\xff"
    box.exec.return_value = MagicMock(stdout="", exit_code=0)
    uploads = backend.upload_files([("bad", b""), ("/work/a b/c", b"\xff")])
    assert [r.error for r in uploads] == ["invalid_path", None]
    box.write_file.assert_called_once_with("/work/a b/c", b"\xff")


def test_temporary_sandbox_is_released_on_error():
    client = MagicMock()
    box = running()
    client.sandboxes.create.return_value = box
    with (
        pytest.raises(RuntimeError, match="user error"),
        HeavenSandbox.create(
            client=client, name="tmp", size="medium", seconds=60
        ) as backend,
    ):
        assert backend.id == "owned-id"
        raise RuntimeError("user error")
    client.sandboxes.create.assert_called_once_with(
        "tmp", size="medium", stop_after_seconds=60
    )
    box.__exit__.assert_called_once()


def test_rejected_create_never_adopts_a_name():
    client = MagicMock()
    client.sandboxes.create.side_effect = HeavenError(
        "name in use", code="name_taken", status=409
    )
    with pytest.raises(HeavenError), HeavenSandbox.create(client=client, name="taken"):
        pytest.fail("should not enter")
    client.sandboxes.get.assert_not_called()
    client.sandboxes.create.return_value.delete.assert_not_called()
