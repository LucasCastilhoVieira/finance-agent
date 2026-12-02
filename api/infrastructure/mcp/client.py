from contextlib import asynccontextmanager
from typing import AsyncIterator

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.core.config import get_settings


class MCPSession:
    def __init__(self, session: ClientSession):
        self._session = session

    async def list_tools(self) -> list[dict]:
        result = await self._session.list_tools()
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": tool.inputSchema,
                },
            }
            for tool in result.tools
        ]

    async def call_tool(self, name: str, arguments: dict) -> str:
        result = await self._session.call_tool(name, arguments)
        text = "\n".join(c.text for c in result.content if hasattr(c, "text"))
        if result.isError:
            raise RuntimeError(text or f"MCP tool '{name}' failed")
        return text


class MCPClient:

    def __init__(self):
        settings = get_settings()
        self._params = StdioServerParameters(
            command=settings.MCP_PYTHON_PATH,
            args=["-m", "main"],
            cwd=settings.MCP_SERVER_PATH,
        )

    @asynccontextmanager
    async def session(self) -> AsyncIterator[MCPSession]:
        async with stdio_client(self._params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield MCPSession(session)
