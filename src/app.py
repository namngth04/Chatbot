from __future__ import annotations

import asyncio
import json
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from src.agents.internal import InternalGraphAgent

cli = typer.Typer(help="CLI để tương tác với chatbot nội bộ.")
console = Console()


def _render_trace(trace: list[str]) -> None:
    table = Table(title="Trace", show_header=False, expand=False)
    for idx, step in enumerate(trace, start=1):
        table.add_row(f"{idx}", step)
    console.print(table)


def _render_result(result: dict[str, object]) -> None:
    answer = result.get("final_answer") or result.get("agent_response") or ""
    metadata = result.get("metadata") or {}
    trace = result.get("trace") or []

    if trace:
        _render_trace(trace)

    console.print(
        Panel(
            Text(str(answer)),
            title="Trả lời",
            border_style="cyan",
        )
    )

    if metadata:
        console.print("Metadata:", json.dumps(metadata, ensure_ascii=False, indent=2))


@cli.command()
def chat(
    question: str = typer.Argument(..., help="Câu hỏi cần tra cứu."),
    session: str = typer.Option(
        "cli",
        "--session",
        "-s",
        help="Mã phiên hội thoại để duy trì bộ nhớ.",
    ),
    stream: bool = typer.Option(
        True,
        "--stream/--no-stream",
        help="Có hiển thị cập nhật theo thời gian thực hay không.",
    ),
) -> None:
    """Đặt câu hỏi tới InternalGraphAgent."""
    agent = InternalGraphAgent()

    async def run_stream() -> None:
        last_trace_len = 0
        async for update in agent.stream(question, session_id=session):
            trace = update.get("trace") or []
            if len(trace) > last_trace_len:
                console.print(f"[bold green]→ {trace[-1]}[/bold green]")
                last_trace_len = len(trace)
            if update.get("agent_response"):
                console.print(Panel(update["agent_response"], title="Agent"))
            if update.get("final_answer"):
                console.print(Panel(update["final_answer"], title="Final Answer"))
        console.print("[bold cyan]Hoàn tất.[/bold cyan]")

    async def run_once() -> None:
        result = await agent.run(question, session_id=session)
        _render_result(result)

    if stream:
        asyncio.run(run_stream())
    else:
        asyncio.run(run_once())


@cli.command()
def serve(
    host: str = typer.Option("0.0.0.0", help="Địa chỉ host cho SSE server."),
    port: int = typer.Option(8000, help="Cổng cho SSE server."),
    reload: bool = typer.Option(False, help="Tự động reload khi thay đổi code."),
) -> None:
    """Khởi động FastAPI SSE server."""
    import uvicorn

    console.print(
        f"[bold cyan]Khởi động SSE server tại http://{host}:{port} (reload={reload}).[/bold cyan]"
    )
    uvicorn.run("src.server.sse:app", host=host, port=port, reload=reload)


if __name__ == "__main__":
    cli()

