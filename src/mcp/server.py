from __future__ import annotations

import asyncio
import logging
import os
from typing import Iterable

from fastmcp import FastMCP
from fastmcp.tools.tool import FunctionTool

from src.tools.internal_tools import build_internal_tool_manager

logger = logging.getLogger(__name__)


class InternalMCPServer:
    """MCP server sử dụng hạ tầng SpoonAI để đăng ký tool nội bộ."""

    def __init__(self) -> None:
        self.tool_manager = build_internal_tool_manager()
        self.app = FastMCP(
            name="Internal Knowledge MCP",
            instructions=(
                "Các công cụ này cung cấp khả năng tra cứu nội quy, quy trình và danh bạ nhân sự. "
                "Phản hồi tất cả ở tiếng Việt."
            ),
        )
        self._register_tools()

    def _register_tools(self) -> None:
        for tool in self._iter_tools():
            function_tool = FunctionTool(
                name=tool.name,
                description=tool.description,
                fn=tool.execute,
                parameters=getattr(tool, "parameters", {}),
            )
            self.app.add_tool(function_tool)
            logger.debug("Registered tool %s", tool.name)

    def _iter_tools(self) -> Iterable:
        return self.tool_manager.tools

    async def run_async(
        self,
        *,
        host: str,
        port: int,
        sse_path: str,
    ) -> None:
        await self.app.run_http_async(transport="sse", host=host, port=port, path=sse_path)


server = InternalMCPServer()
app = server.app


def main() -> None:
    host = os.getenv("MCP_HOST", "0.0.0.0")
    port = int(os.getenv("MCP_PORT", "8765"))
    sse_path = os.getenv("MCP_SSE_ENDPOINT", "/sse")

    logger.info("Starting MCP server on %s:%s (SSE path=%s)", host, port, sse_path)
    asyncio.run(
        server.run_async(host=host, port=port, sse_path=sse_path)
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()