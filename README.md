# Heaven (heaven.dev) for Deep Agents

Use a persistent Linux Computer in a Heaven pool for Deep Agents commands and filesystem tools. Install `langchain-heaven` alongside Deep Agents 0.7.x (0.7.43 or newer). Set `HEAVEN_API_KEY` in the host application.

```sh
pip install langchain-heaven
```

```python
from deepagents import create_deep_agent
from heaven import Heaven
from langchain_heaven import HeavenSandbox

with HeavenSandbox.create(client=Heaven(), pool="my-pool") as backend:
    agent = create_deep_agent(backend=backend)
    print(backend.execute("uname -s").output)
```

Pass `organization` when needed. The context manager deletes the Computer it creates. To keep an existing Computer, use `HeavenSandbox(client=Heaven(), computer=computer_id)` with its immutable ID. The application then owns that Computer's lifecycle.

Transfers support absolute paths and binary files. The default Heaven image supplies the shell, GNU coreutils and Python 3 used by filesystem tools. The default command timeout is 30 minutes. An explicit zero uses Heaven's one-hour execution limit. The adapter retains the first 4 MiB of output and reports truncation. Async methods use the Deep Agents sync-to-thread implementations.

Deep Agents Code discovers the installed backend under `heaven`. Set `HEAVEN_POOL` (and `HEAVEN_ORGANIZATION` if needed), then use `dcode --sandbox heaven` from the same Python environment. Supplying an existing running Computer with `--sandbox-id` leaves its lifecycle with the application.

See the [Heaven SDK guide](https://heaven.dev/docs/sdks).
