"""Optional entry point loaded by Deep Agents Code when it is installed."""

from deepagents_code.integrations.sandbox_provider import (  # ty: ignore[import-not-found]
    SandboxNotFoundError,
    SandboxProvider,
    SandboxProviderMetadata,
)
from heaven import HeavenError

from langchain_heaven.sandbox import HeavenSandbox, _client_from_env, _create


class HeavenProvider(SandboxProvider):
    """Create session-owned sandboxes and reconnect to explicitly supplied IDs."""

    @property
    def metadata(self) -> SandboxProviderMetadata:
        return SandboxProviderMetadata(name="heaven", working_dir="/work")

    def get_or_create(
        self, *, sandbox_id: str | None = None, **kwargs: object
    ) -> HeavenSandbox:
        if kwargs:
            raise ValueError(
                f"Unsupported Heaven provider options: {', '.join(sorted(kwargs))}"
            )
        client = _client_from_env()
        if sandbox_id is not None:
            try:
                details = client.sandboxes.get(sandbox_id)
            except HeavenError as exc:
                if exc.code != "not_found":
                    raise
                raise SandboxNotFoundError(sandbox_id) from exc
            return HeavenSandbox(sandbox=details)
        return HeavenSandbox(sandbox=_create(client))

    def delete(self, *, sandbox_id: str, **kwargs: object) -> None:
        if kwargs:
            raise ValueError(
                f"Unsupported Heaven provider options: {', '.join(sorted(kwargs))}"
            )
        client = _client_from_env()
        try:
            box = client.sandboxes.get(sandbox_id)
        except HeavenError as exc:
            if exc.code != "not_found":
                raise
            return
        if box.id != sandbox_id:
            raise ValueError("Delete requires a stable sandbox ID.")
        box.delete()
