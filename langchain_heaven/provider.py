"""Optional entry point loaded by Deep Agents Code when it is installed."""

import os

from deepagents_code.integrations.sandbox_provider import (  # ty: ignore[import-not-found]
    SandboxNotFoundError,
    SandboxProvider,
    SandboxProviderMetadata,
)
from heaven import Heaven, NotFoundError

from langchain_heaven.sandbox import HeavenSandbox, _create_computer, _delete_computer


class HeavenProvider(SandboxProvider):
    """Create session-owned Computers and reconnect to explicitly supplied IDs."""

    @property
    def metadata(self) -> SandboxProviderMetadata:
        return SandboxProviderMetadata(name="heaven", working_dir="/home/heaven")

    def get_or_create(
        self, *, sandbox_id: str | None = None, **kwargs: object
    ) -> HeavenSandbox:
        if kwargs:
            raise ValueError(
                f"Unsupported Heaven provider options: {', '.join(sorted(kwargs))}"
            )
        client = Heaven()
        if sandbox_id is not None:
            try:
                details = client.computers.get(sandbox_id)
            except NotFoundError as exc:
                raise SandboxNotFoundError(sandbox_id) from exc
            if details.state != "running":
                raise RuntimeError(
                    f"Computer is {details.state}. Start it before connecting."
                )
            return HeavenSandbox(client=client, computer=details.id)
        pool = os.environ.get("HEAVEN_POOL")
        if not pool:
            raise ValueError("Set HEAVEN_POOL before creating a Computer.")
        return HeavenSandbox(
            client=client,
            computer=_create_computer(
                client, pool, None, os.getenv("HEAVEN_ORGANIZATION")
            ),
        )

    def delete(self, *, sandbox_id: str, **kwargs: object) -> None:
        if kwargs:
            raise ValueError(
                f"Unsupported Heaven provider options: {', '.join(sorted(kwargs))}"
            )
        _delete_computer(Heaven(), sandbox_id)
