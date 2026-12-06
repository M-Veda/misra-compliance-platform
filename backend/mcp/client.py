"""One lifespan-owned stdio subprocess and multiplexed official MCP session."""

import asyncio
import json
import logging
import os
import sys
import secrets
from pathlib import Path
from mcp import ClientSession, StdioServerParameters, stdio_client

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = frozenset(
    "get_supported_rules parse_source analyze_source explain_violation answer_code_question review_patch preview_patch apply_patch apply_bulk_patches verify_source get_agent_status".split()
)
logger = logging.getLogger(__name__)


class WorkflowError(RuntimeError):
    def __init__(self, message, status=503):
        super().__init__(message)
        self.status = status


class MCPClient:
    def __init__(self, command=None):
        self.command = command or sys.executable
        self.lock = asyncio.Lock()
        self.owner = None
        self.session = None
        self.names = set()
        self.protocol = None
        self.receipt_key = secrets.token_hex(32)

    async def _own(self, ready, stop):
        # AnyIO cancel scopes must be entered and exited in the same task.
        try:
            params = StdioServerParameters(
                command=self.command,
                args=["-m", "mcp_server.server"],
                cwd=str(ROOT),
                env={
                    **os.environ,
                    "PYTHONUTF8": "1",
                    "MISRA_RECEIPT_KEY": self.receipt_key,
                },
            )
            async with (
                stdio_client(params) as streams,
                ClientSession(*streams, read_timeout_seconds=180) as session,
            ):
                hello = await asyncio.wait_for(session.initialize(), 15)
                listing = await asyncio.wait_for(session.list_tools(), 15)
                names = {t.name for t in listing.tools}
                if missing := REQUIRED - names:
                    raise WorkflowError(f"MCP discovery missing {sorted(missing)}")
                self.protocol, self.names, self.session = (
                    hello.protocol_version,
                    names,
                    session,
                )
                ready.set_result(session)
                await stop.wait()
        except BaseException as exc:
            if not ready.done():
                ready.set_exception(
                    WorkflowError(f"MCP initialization failed: {exc!r}")
                )
            logger.warning("MCP session closed: %r", exc)
        finally:
            self.session = None
            self.names = set()

    async def connect(self):
        async with self.lock:
            if self.session is not None:
                return self.session
            if self.owner is not None:
                self.stop.set()
                await self.owner
            self.stop = asyncio.Event()
            ready = asyncio.get_running_loop().create_future()
            self.owner = asyncio.create_task(self._own(ready, self.stop))
            try:
                return await asyncio.wait_for(asyncio.shield(ready), 35)
            except TimeoutError as exc:
                self.owner.cancel()
                await self.owner
                raise WorkflowError("MCP startup timed out.") from exc

    async def close(self, failed_session=None):
        async with self.lock:
            if failed_session is not None and self.session is not failed_session:
                return
            if self.owner:
                self.stop.set()
                await self.owner
                self.owner = None

    async def call(self, name, args=None):
        session = await self.connect()
        try:
            response = await session.call_tool(
                name, args or {}, read_timeout_seconds=180
            )
        except Exception as exc:
            await self.close(session)
            raise WorkflowError(
                f"MCP transport failed during {name}. Retry the request to reconnect."
            ) from exc
        if response.is_error:
            message = response.content[0].text
            try:
                detail = json.loads(message)
            except (ValueError, TypeError):
                detail = {}
            raise WorkflowError(
                detail.get("error", message),
                {"invalid_request": 422, "tool_failure": 500}.get(
                    detail.get("kind"), 503
                ),
            )
        if not isinstance(response.structured_content, dict):
            raise WorkflowError(f"{name} returned no structured result.", 502)
        return response.structured_content
