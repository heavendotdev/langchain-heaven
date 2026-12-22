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
from heaven import Heaven, HeavenError, Sandbox


def _client_from_env() -> Heaven:
    """Keep automated sessions independent of any saved CLI login."""
    key = os.environ.get("HEAVEN_API_KEY", "").strip()
    if not key:
        raise ValueError("Set HEAVEN_API_KEY to a project key.")
    return Heaven(api_key=key)


def _file_error(exc: HeavenError) -> str:
    if exc.code == "not_found":
        return "file_not_found"
    if exc.code in ("permission_missing", "forbidden"):
        return "permission_denied"
    if exc.code == "invalid_request":
        return "invalid_path"
    return str(exc)


def _create(
    client: Heaven,
    name: str | None = None,
    size: str | None = None,
    seconds: int | None = None,
) -> Sandbox:
    """Wait for a new sandbox. The SDK deletes one that does not start."""
    return client.sandboxes.create(
        name or f"deepagents-{uuid4().hex[:12]}", size=size, stop_after_seconds=seconds
    )


class HeavenSandbox(BaseSandbox):
    """Borrow a running sandbox, or own one for the duration of create()."""

    enable_capture_offload = True

    def __init__(self, *, sandbox: Sandbox, timeout: int = 1800) -> None:
        if sandbox.state != "running":
            raise ValueError(f"Sandbox is {sandbox.state}. Start it before connecting.")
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
        with _create(client, name, size, seconds) as box:
            yield cls(sandbox=box)

    def execute(self, command: str, *, timeout: int | None = None) -> ExecuteResponse:
        """Collect interleaved output and the guest exit status."""
        seconds = self._timeout if timeout is None else timeout
        if type(seconds) is not int or seconds < 0:
            raise ValueError("timeout must be nonnegative")
        # Enforce shorter deadlines in the guest and leave time for the exit frame.
        if seconds:
            command = f"timeout -k 1s {seconds}s sh -c {shlex.quote(command)}"
        # One stream, in the order it was written.
        job = self._box.exec(
            f"exec 2>&1\n{command}", timeout=seconds + 5 if seconds else 3660
        )
        return ExecuteResponse(
            output=job.stdout, exit_code=job.exit_code, truncated=job.truncated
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

    def _missing(self, path: str) -> str | None:
        """Heaven does not say why it cannot read a path, so look at it."""
        quoted = shlex.quote(path)
        look = self._box.exec(
            f"test -e {quoted} || exit 3; test ! -d {quoted} || exit 4"
        )
        return {3: "file_not_found", 4: "is_directory"}.get(look.exit_code or 0)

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
                    if exc.code == "file_refused":
                        error = self._missing(path) or error
            results.append(
                FileDownloadResponse(path=path, content=content, error=error)
            )
        return results
