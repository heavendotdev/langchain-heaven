"""Create a Computer, run a command and verify a binary transfer."""

import os
from uuid import uuid4

from heaven import Heaven

from langchain_heaven import HeavenSandbox

with HeavenSandbox.create(
    client=Heaven(),
    pool=os.environ["HEAVEN_POOL"],
    organization=os.getenv("HEAVEN_ORGANIZATION"),
    name=f"sbx-test-d-{uuid4().hex[:10]}",
) as sandbox:
    result = sandbox.execute("uname -s")
    if result.exit_code != 0 or result.output.strip() != "Linux":
        raise RuntimeError("Expected Linux from the guest")
    path = "/tmp/heaven-example.bin"
    data = bytes(range(256))
    if sandbox.upload_files([(path, data)])[0].error:
        raise RuntimeError("Upload failed")
    if sandbox.download_files([path])[0].content != data:
        raise RuntimeError("Download mismatch")
