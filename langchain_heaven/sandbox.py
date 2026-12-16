"""Run Deep Agents shell and filesystem tools on a Heaven project sandbox."""

from __future__ import annotations

import os
import posixpath
import shlex
from collections.abc import Generator
from contextlib import contextmanager
from uuid import uuid4

from deepagents.backends.protocol import (
    ExecuteResponse,
    FileDownloadResponse,
    FileUploadResponse,
)
from deepagents.backends.sandbox import BaseSandbox
from heaven import (
    DeniedError,
    Heaven,
    HeavenError,
    InvalidError,
    NotFoundError,
    Sandbox,
)

_OUTPUT_LIMIT = 96 * 1024


def _client_from_env() -> Heaven:
    """Keep automated sessions independent of any saved CLI login."""
    key = os.environ.get("HEAVEN_API_KEY", "").strip()
    if not key:
        raise ValueError("Set HEAVEN_API_KEY to a project key.")
    return Heaven(api_key=key)


def _file_error(exc: HeavenError) -> str:
    if isinstance(exc, NotFoundError):
        return "file_not_found"
    if isinstance(exc, DeniedError):
        return "permission_denied"
    if isinstance(exc, InvalidError):
        return "invalid_path"
    return str(exc)


def _discard(client: Heaven, box: Sandbox) -> None:
    """Release only the accepted request, even if scheduling beats cancellation."""
    try:
        if box.phase == "queued":
            try:
                box.cancel()
                return
            except HeavenError as error:
                if error.status != 409:
                    raise
                box = client.sandboxes.ticket(box.ticket)
        if box.phase != "closed" or box.persistence:
            box.delete()
    except NotFoundError:
        pass


def _create(
    client: Heaven,
    name: str | None = None,
    size: str | None = None,
    seconds: int | None = None,
) -> Sandbox:
    box = client.sandboxes.create(
        name or f"deepagents-{uuid4().hex[:12]}", size=size, seconds=seconds, wait=False
    )
    try:
        return box.wait()
    except BaseException:
        _discard(client, box)
        raise


class HeavenSandbox(BaseSandbox):
    """Borrow a running sandbox, or own one for the duration of create()."""

    enable_capture_offload = True

    def __init__(self, *, sandbox: Sandbox, timeout: int = 1800) -> None:
        if sandbox.phase != "running":
            raise ValueError(f"Sandbox is {sandbox.phase}. Start it before connecting.")
        self._box = sandbox
        self._timeout = timeout

    @property
    def id(self) -> str:
        return self._box.id

    @classmethod
    @contextmanager
    def create(
        cls,
        *,
        client: Heaven,
        name: str | None = None,
        size: str | None = None,
        seconds: int | None = None,
    ) -> Generator[HeavenSandbox, None, None]:
        """Create a temporary sandbox and discard it on context exit."""
        box = _create(client, name, size, seconds)
        try:
            yield cls(sandbox=box)
        finally:
            _discard(client, box)

    def execute(self, command: str, *, timeout: int | None = None) -> ExecuteResponse:
        """Collect interleaved output and the guest exit status."""
        seconds = self._timeout if timeout is None else timeout
        if type(seconds) is not int or seconds < 0:
            raise ValueError("timeout must be nonnegative")
        # Enforce shorter deadlines in the guest and leave time for the exit frame.
        if seconds:
            command = f"timeout -k 1s {seconds}s sh -c {shlex.quote(command)}"
        job = self._box.exec(command, timeout=seconds + 5 if seconds else 3660)
        # At the retention boundary the result can omit the middle of the log.
        return ExecuteResponse(
            output=job.text,
            exit_code=job.exit_code,
            truncated=len(job.output) >= _OUTPUT_LIMIT,
        )

    def upload_files(self, files: list[tuple[str, bytes]]) -> list[FileUploadResponse]:
        """Create parent directories and return one result per input file."""
        results = []
        for path, data in files:
            error = None
            if not path.startswith("/") or "\x00" in path:
                error = "invalid_path"
            else:
                try:
                    parent = posixpath.dirname(path)
                    prepared = self.execute(f"mkdir -p -- {shlex.quote(parent)}")
                    if prepared.exit_code:
                        error = prepared.output.strip() or "invalid_path"
                    else:
                        self._box.write_file(path, data)
                except HeavenError as exc:
                    error = _file_error(exc)
            results.append(FileUploadResponse(path=path, error=error))
        return results

    def download_files(self, paths: list[str]) -> list[FileDownloadResponse]:
        """Read bytes in input order, preserving individual transfer errors."""
        results = []
        for path in paths:
            error = None
            content = None
            if not path.startswith("/") or "\x00" in path:
                error = "invalid_path"
            else:
                try:
                    content = self._box.read_file(path)
                except HeavenError as exc:
                    error = _file_error(exc)
            results.append(
                FileDownloadResponse(path=path, content=content, error=error)
            )
        return results
