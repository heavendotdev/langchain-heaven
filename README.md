# Heaven for Deep Agents

[Heaven](https://heaven.dev) provides fast, reliable, and cheap sandboxes for coding agents. Run shell commands and filesystem tools inside an isolated Linux VM.

Install `pip install langchain-heaven` with Deep Agents 0.7.43 or later in the 0.7 series. It installs Heaven SDK 0.11. Set `HEAVEN_API_KEY` in the host environment to a [project key](https://heaven.dev/docs/keys) with permission to create, inspect, cancel and delete sandboxes, execute jobs, read results and transfer files. Check the [project budget](https://heaven.dev/docs/spending) before running.

```python
import os

from deepagents import create_deep_agent
from heaven import Heaven
from langchain_heaven import HeavenSandbox

client = Heaven(api_key=os.environ["HEAVEN_API_KEY"].strip())
with HeavenSandbox.create(client=client, size="small", seconds=600) as backend:
    agent = create_deep_agent(backend=backend)
    print(backend.execute("uname -s").output)
```

The context manager deletes its temporary sandbox on exit. To keep an existing running sandbox, use `HeavenSandbox(sandbox=client.sandboxes.get(sandbox_id))`. Your application controls its lifetime. Disconnecting leaves it running until stopped or its run limit is reached.

## Upgrading from 0.1

Replace pool and organization options with a project key. Choose a size and an optional run limit in seconds. Supply absolute file paths under `/work`. Each transfer supports up to 1 MiB. Commands return combined output and a guest exit code. Heaven keeps up to 8 MiB of it, and the adapter says when some is missing. Redirect longer logs to a file. Command timeouts default to 30 minutes. Zero disables the guest deadline and allows up to 61 minutes for the SDK wait. With `seconds`, the sandbox also stops that long after it started and keeps its files.

Deep Agents Code discovers the installed provider as `heaven`. It requires a nonblank `HEAVEN_API_KEY` for creation, reconnection and deletion. It never falls back to a saved CLI login. Run `dcode --sandbox heaven` in the same Python environment for a session-owned sandbox or use `--sandbox-id` to borrow a running sandbox. Async methods use Deep Agents' sync-to-thread implementations.

See the [Heaven SDK guide](https://heaven.dev/docs/sdks).
