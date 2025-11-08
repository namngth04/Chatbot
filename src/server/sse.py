from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, AsyncIterator, Dict, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src.agents.internal import InternalGraphAgent

logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    question: str = Field(..., description="Câu hỏi của nhân viên.")
    session_id: Optional[str] = Field(
        default=None,
        description="Mã phiên hội thoại để duy trì bộ nhớ.",
    )


def _get_agent(app: FastAPI) -> InternalGraphAgent:
    agent = getattr(app.state, "agent", None)
    if agent is None:
        agent = InternalGraphAgent()
        app.state.agent = agent
    return agent


async def _stream_updates(
    agent: InternalGraphAgent,
    question: str,
    session_id: Optional[str],
) -> AsyncIterator[str]:
    try:
        async for update in agent.stream(question, session_id=session_id):
            payload = {
                "trace": update.get("trace"),
                "intent": update.get("intent"),
                "metadata": update.get("metadata"),
                "policy_results": update.get("policy_results"),
                "process_results": update.get("process_results"),
                "hr_results": update.get("hr_results"),
                "agent_response": update.get("agent_response"),
                "final_answer": update.get("final_answer"),
            }
            data = json.dumps(payload, ensure_ascii=False)
            yield f"data: {data}\n\n"
        yield "data: {\"event\": \"done\"}\n\n"
    except asyncio.CancelledError:  # pragma: no cover - cancellation path
        logger.info("SSE stream cancelled by client.")
        raise
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Streaming failed: %s", exc)
        error_payload = json.dumps({"error": str(exc)}, ensure_ascii=False)
        yield f"data: {error_payload}\n\n"


def create_app() -> FastAPI:
    app = FastAPI(
        title="Internal Chatbot SSE",
        description="FastAPI server cung cấp endpoint SSE cho chatbot nội bộ.",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.on_event("startup")
    async def on_startup() -> None:  # pragma: no cover - FastAPI lifecycle
        app.state.agent = InternalGraphAgent()
        logger.info("InternalGraphAgent đã sẵn sàng cho SSE server.")

    @app.on_event("shutdown")
    async def on_shutdown() -> None:  # pragma: no cover - FastAPI lifecycle
        agent = getattr(app.state, "agent", None)
        if agent:
            logger.info("Đóng SSE server và giải phóng agent.")
        app.state.agent = None

    @app.get("/healthz")
    async def healthcheck() -> Dict[str, str]:
        return {"status": "ok"}

    @app.post("/chat")
    async def chat(payload: ChatRequest) -> Dict[str, Any]:
        agent = _get_agent(app)
        if not payload.question.strip():
            raise HTTPException(status_code=400, detail="question phải khác rỗng.")

        result = await agent.run(
            payload.question,
            session_id=payload.session_id,
        )
        return {
            "answer": result.get("final_answer"),
            "intent": result.get("intent"),
            "trace": result.get("trace"),
            "metadata": result.get("metadata"),
            "policy_results": result.get("policy_results"),
            "process_results": result.get("process_results"),
            "hr_results": result.get("hr_results"),
        }

    @app.get("/chat/stream")
    async def chat_stream(
        question: str = Query(..., description="Câu hỏi cần giải đáp."),
        session_id: Optional[str] = Query(
            default=None, description="Mã phiên hội thoại để duy trì bộ nhớ."
        ),
    ) -> StreamingResponse:
        agent = _get_agent(app)
        if not question.strip():
            raise HTTPException(status_code=400, detail="question phải khác rỗng.")

        generator = _stream_updates(agent, question, session_id)
        return StreamingResponse(generator, media_type="text/event-stream")

    return app


app = create_app()

