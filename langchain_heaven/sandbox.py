"""Run Deep Agents shell and filesystem tools on a Heaven Computer."""

from __future__ import annotations

import io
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
from heaven import DeniedError, Heaven, HeavenError, InvalidError, NotFoundError

_OUTPUT_LIMIT = 4 * 1024 * 1024


def _file_error(exc: HeavenError) -> str:
    if isinstance(exc, NotFoundError):
        return "file_not_found"
    if isinstance(exc, DeniedError):
        return "permission_denied"
    if isinstance(exc, InvalidError):
        return "invalid_path"
    return str(exc)


def _delete_computer(client: Heaven, computer: str) -> None:
    removed = client.computers.delete(computer).results[0]
    if removed.error and not isinstance(removed.error, NotFoundError):
        raise removed.error
    if removed.operation:
        op = client.operations.wait(removed.operation)
        if not op.ok:
            raise RuntimeError(op.message or f"Delete ended in state {op.state}")
    elif not isinstance(removed.error, NotFoundError):
        raise RuntimeError("Deletion returned no operation.")


def _create_computer(
    client: Heaven, pool: str, name: str | None, organization: str | None
) -> str:
    result = client.computers.create(
        name or f"deepagents-{uuid4().hex[:12]}",
        pool=pool,
        organization=organization,
    )
    computer = result.operation.computer_id
    if not computer:
        raise RuntimeError("Creation returned no Computer ID.")
    try:
        op = client.operations.wait(result.operation)
        if not op.ok:
            raise RuntimeError(op.message or f"Create ended in state {op.state}")
        return computer
    except BaseException:
        _delete_computer(client, computer)
        raise


class HeavenSandbox(BaseSandbox):
    """Bind to a running Computer by ID, or provision one with `create`."""

    enable_capture_offload = True

    def __init__(self, *, client: Heaven, computer: str, timeout: int = 1800) -> None:
        self._client = client
        self._computer = computer
        self._timeout = timeout

    @property
    def id(self) -> str:
        """The reference used for shell and file operations."""
        return self._computer

    @classmethod
    @contextmanager
    def create(
        cls,
        *,
        client: Heaven,
        pool: str,
        name: str | None = None,
        organization: str | None = None,
    ) -> Generator[HeavenSandbox, None, None]:
        """Create a Computer and delete that exact Computer on context exit."""
        computer = _create_computer(client, pool, name, organization)
        try:
            yield cls(client=client, computer=computer)
        finally:
            _delete_computer(client, computer)

    def execute(self, command: str, *, timeout: int | None = None) -> ExecuteResponse:
        """Collect interleaved output and the guest exit status."""
        seconds = self._timeout if timeout is None else timeout
        if seconds < 0:
            raise ValueError("timeout must be nonnegative")
        # Enforce shorter deadlines in the guest and leave time for the exit frame.
        if seconds:
            command = f"timeout -k 1s {seconds}s sh -c {shlex.quote(command)}"
        output = bytearray()
        truncated = False
        with self._client.exec_stream(
            self.id, command, timeout=min(seconds + 5, 3660) if seconds else 3660
        ) as run:
            for chunk in run:
                remaining = _OUTPUT_LIMIT - len(output)
                output.extend(chunk.data[:remaining])
                truncated |= len(chunk.data) > remaining
            return ExecuteResponse(
                output=output.decode(errors="replace"),
                exit_code=run.exit_code,
                truncated=truncated,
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
                        self._client.files.upload(self.id, path, data)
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
                    target = io.BytesIO()
                    self._client.files.download(self.id, path, target)
                    content = target.getvalue()
                except HeavenError as exc:
                    error = _file_error(exc)
            results.append(
                FileDownloadResponse(path=path, content=content, error=error)
            )
        return results
