from unittest.mock import MagicMock

import pytest
from heaven import HeavenError, NotFoundError, Sandbox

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
    return MagicMock(spec=Sandbox, id="owned-id", phase="running")


def test_borrowed_sandbox_uses_id_and_preserves_exit_status():
    box = running()
    backend = HeavenSandbox(sandbox=box)
    box.exec.return_value = MagicMock(text="ab", output=b"ab", exit_code=7)
    result = backend.execute("exit 7", timeout=0)
    assert backend.id == "owned-id"
    assert result.output == "ab"
    assert result.exit_code == 7
    assert not result.truncated
    box.exec.assert_called_once_with("exit 7", timeout=3660)
    box.delete.assert_not_called()


def test_guest_deadline_and_retained_output():
    box = running()
    box.exec.return_value = MagicMock(
        text="log", output=b"x" * (96 * 1024), exit_code=124
    )
    result = HeavenSandbox(sandbox=box).execute("sleep 9", timeout=4)
    box.exec.assert_called_once_with("timeout -k 1s 4s sh -c 'sleep 9'", timeout=9)
    assert result.truncated and result.exit_code == 124


def test_partial_transfers_and_invalid_paths():
    box = running()
    backend = HeavenSandbox(sandbox=box)
    box.read_file.side_effect = [NotFoundError("missing"), b"\xff"]
    result = backend.download_files(["relative", "/work/missing", "/work/b"])
    assert [r.error for r in result] == ["invalid_path", "file_not_found", None]
    assert result[2].content == b"\xff"
    box.exec.return_value = MagicMock(text="", output=b"", exit_code=0)
    uploads = backend.upload_files([("bad", b""), ("/work/a b/c", b"\xff")])
    assert [r.error for r in uploads] == ["invalid_path", None]
    box.write_file.assert_called_once_with("/work/a b/c", b"\xff")


def test_temporary_sandbox_is_released_on_error():
    client = MagicMock()
    box = running()
    client.sandboxes.create.return_value.wait.return_value = box
    with (
        pytest.raises(RuntimeError, match="user error"),
        HeavenSandbox.create(
            client=client, name="tmp", size="medium", seconds=60
        ) as backend,
    ):
        assert backend.id == "owned-id"
        raise RuntimeError("user error")
    client.sandboxes.create.assert_called_once_with(
        "tmp", size="medium", seconds=60, wait=False
    )
    box.delete.assert_called_once_with()


@pytest.mark.parametrize("race", [False, True])
def test_cancel_or_delete_accepted_ticket_on_startup_failure(race):
    client = MagicMock()
    accepted = client.sandboxes.create.return_value
    accepted.phase = "queued"
    accepted.ticket = "ticket-1"
    accepted.wait.side_effect = TimeoutError()
    box = running()
    if race:
        accepted.cancel.side_effect = HeavenError("dispatched", status=409)
        client.sandboxes.ticket.return_value = box
    with pytest.raises(TimeoutError), HeavenSandbox.create(client=client):
        pytest.fail("should not enter")
    accepted.cancel.assert_called_once_with()
    if race:
        client.sandboxes.ticket.assert_called_once_with("ticket-1")
        box.delete.assert_called_once_with()
    else:
        client.sandboxes.ticket.assert_not_called()
    accepted.delete.assert_not_called()


def test_rejected_create_never_adopts_a_name():
    client = MagicMock()
    client.sandboxes.create.side_effect = HeavenError("name in use", status=409)
    with pytest.raises(HeavenError), HeavenSandbox.create(client=client, name="taken"):
        pytest.fail("should not enter")
    client.sandboxes.connect.assert_not_called()
    client.sandboxes.create.return_value.delete.assert_not_called()
