"""Run with Python 3.14, deepagents-code and the installed vendor package."""

from unittest.mock import MagicMock, patch

from deepagents_code.integrations.sandbox_factory import create_sandbox
from deepagents_code.integrations.sandbox_registry import SandboxRegistry

from langchain_heaven.provider import HeavenProvider


def test_installed_provider_is_discovered():
    registry = SandboxRegistry()
    assert "heaven" in registry.available_providers()
    assert isinstance(registry.create_provider("heaven"), HeavenProvider)
    assert registry.provider_metadata("heaven").working_dir == "/work"


def test_cli_leaves_an_attached_sandbox_alone():
    with patch("langchain_heaven.provider.Heaven") as client:
        client.return_value.sandboxes.connect.return_value = MagicMock(
            id="owned-id", phase="running"
        )
        with create_sandbox("heaven", sandbox_id="my-project") as backend:
            assert backend.id == "owned-id"
        client.return_value.sandboxes.connect.return_value.delete.assert_not_called()


def test_cli_deletes_the_sandbox_it_provisions():
    with patch("langchain_heaven.provider.Heaven") as client_type:
        api = client_type.return_value.sandboxes
        box = MagicMock(id="new-id", phase="running")
        api.create.return_value.wait.return_value = box
        api.connect.return_value = box
        with create_sandbox("heaven") as backend:
            assert backend.id == "new-id"
        api.connect.assert_called_once_with("new-id")
        box.delete.assert_called_once_with()
