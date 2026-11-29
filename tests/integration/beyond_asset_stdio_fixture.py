"""Route a real beyond stdio client to the bound worker with a simulated Rhino."""

import asyncio
import os
from pathlib import Path
import sys

import mcp_types as types

import codex_host
from render_tool_declarations import ROOT, open_stdio, stdio_parameters

sys.path.insert(0, str(ROOT / "src/beyond/tests"))
import offline_rhino


async def run(root):
    terminal = stdio_parameters("terminal", root / "worker")
    for name in terminal.env:
        if name.startswith("RHINO_MCP_"):
            os.environ[name] = terminal.env[name]

    async with open_stdio(terminal) as (worker_client, _):
        class StdioWorker(offline_rhino.WorkerDouble):
            async def call(self, name, arguments, *, caller_request_id=None):
                result = await worker_client.call_tool(name, arguments)
                return types.CallToolResult.model_validate(result.model_dump(mode="json"))

        offline_rhino.WorkerDouble = StdioWorker
        catalog = offline_rhino.CATALOG = await asyncio.to_thread(codex_host.load_catalog)
        target = offline_rhino.OfflineRhino(root / "host-model", "asset-fixture", pid=2999952)
        async with offline_rhino.broker_for(root / "host", [target]) as broker:
            adapter = codex_host.SessionAdapter
            codex_host.SessionAdapter = lambda catalog, data: adapter(
                catalog, data, broker_factory=lambda *_args, **_kwargs: broker,
            )
            await codex_host.serve(catalog, root / "host")


if __name__ == "__main__":
    asyncio.run(run(Path(os.environ["ALMOND_TEST_ROOT"])))
