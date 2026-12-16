"""Create a project sandbox, run a command and verify a binary transfer."""

import os
from uuid import uuid4

from heaven import Heaven

from langchain_heaven import HeavenSandbox

with HeavenSandbox.create(
    client=Heaven(api_key=os.environ["HEAVEN_API_KEY"].strip()),
    seconds=600,
    name=f"sbx-test-d-{uuid4().hex[:10]}",
) as sandbox:
    result = sandbox.execute("uname -s")
    if result.exit_code != 0 or result.output.strip() != "Linux":
        raise RuntimeError("Expected Linux from the guest")
    path = "/work/heaven-example.bin"
    data = bytes(range(256))
    if sandbox.upload_files([(path, data)])[0].error:
        raise RuntimeError("Upload failed")
    if sandbox.download_files([path])[0].content != data:
        raise RuntimeError("Download mismatch")
