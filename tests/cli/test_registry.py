"""Run with Python 3.14, deepagents-code and the installed vendor package."""

from unittest.mock import MagicMock, patch

from deepagents_code.integrations.sandbox_factory import create_sandbox
from deepagents_code.integrations.sandbox_registry import SandboxRegistry

from langchain_heaven.provider import HeavenProvider


def test_installed_provider_is_discovered():
    registry = SandboxRegistry()
    assert "heaven" in registry.available_providers()
    assert isinstance(registry.create_provider("heaven"), HeavenProvider)
    assert registry.provider_metadata("heaven").working_dir == "/home/heaven"


def test_cli_leaves_an_attached_computer_alone():
    with patch("langchain_heaven.provider.Heaven") as client:
        client.return_value.computers.get.return_value = MagicMock(
            id="owned-id", state="running"
        )
        with create_sandbox("heaven", sandbox_id="my-project") as backend:
            assert backend.id == "owned-id"
        client.return_value.computers.delete.assert_not_called()


def test_cli_deletes_the_computer_it_provisions(monkeypatch):
    monkeypatch.setenv("HEAVEN_POOL", "some-pool")
    with patch("langchain_heaven.provider.Heaven") as client_type:
        client = client_type.return_value
        client.computers.create.return_value.operation.computer_id = "new-id"
        client.computers.delete.return_value.results = [MagicMock(error=None)]
        with create_sandbox("heaven") as backend:
            assert backend.id == "new-id"
        client.computers.delete.assert_called_once_with("new-id")
