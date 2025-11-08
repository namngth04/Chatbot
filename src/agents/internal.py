from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any, Dict, List, Optional, TypedDict

from spoon_ai.chat import ChatBot
from spoon_ai.graph import END
from spoon_ai.graph.builder import DeclarativeGraphBuilder, EdgeSpec, GraphTemplate, HighLevelGraphAPI, NodeSpec
from spoon_ai.graph.config import GraphConfig

from src.tools.internal_tools import build_internal_tool_manager

logger = logging.getLogger(__name__)


class InternalChatState(TypedDict, total=False):
    user_input: str
    question: str
    original_question: str
    intent: str
    preferred_tool: str
    routing_reason: str
    trace: List[str]
    errors: List[str]
    metadata: Dict[str, Any]
    policy_results: List[Dict[str, Any]]
    process_results: List[Dict[str, Any]]
    hr_results: Dict[str, Any]
    memory: Dict[str, Any]
    agent_response: str
    final_answer: str


class InternalGraphAgent:
    """Declarative graph agent orchestrating internal knowledge tools."""

    def __init__(self) -> None:
        self.tool_manager = build_internal_tool_manager()
        self.chatbot = self._build_chatbot()
        self.api = HighLevelGraphAPI(InternalChatState)
        self.graph = self._build_graph()
        self.compiled_graph = self.graph.compile()

    # ------------------------------------------------------------------
    # Graph construction
    # ------------------------------------------------------------------

    def _build_graph(self):
        builder = DeclarativeGraphBuilder(InternalChatState)
        nodes = [
            NodeSpec("prepare_input", self._prepare_input),
            NodeSpec("llm_route", self._llm_route),
            NodeSpec("keyword_route", self._keyword_route),
            NodeSpec("policy_context", self._policy_context),
            NodeSpec("process_context", self._process_context),
            NodeSpec("hr_context", self._hr_context),
            NodeSpec("agent_delegate", self._agent_delegate),
            NodeSpec("finalize", self._finalize),
        ]

        edges = [
            EdgeSpec("prepare_input", "llm_route"),
            EdgeSpec("policy_context", "agent_delegate"),
            EdgeSpec("process_context", "agent_delegate"),
            EdgeSpec("hr_context", "agent_delegate"),
            EdgeSpec("agent_delegate", "finalize"),
        ]

        config = GraphConfig(max_iterations=20)

        template = GraphTemplate(
            entry_point="prepare_input",
            nodes=nodes,
            edges=edges,
            parallel_groups=[],
            config=config,
        )

        graph = builder.build(template)
        graph.add_conditional_edges(
            "llm_route",
            self._route_after_llm,
            {
                "policy": "policy_context",
                "process": "process_context",
                "hr": "hr_context",
                "fallback": "keyword_route",
            },
        )
        graph.add_conditional_edges(
            "keyword_route",
            self._route_after_keywords,
            {
                "policy": "policy_context",
                "process": "process_context",
                "hr": "hr_context",
                "default": "policy_context",
            },
        )
        return graph

    # ------------------------------------------------------------------
    # Node implementations
    # ------------------------------------------------------------------

    async def _prepare_input(
        self, state: InternalChatState, config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        raw_question = (state.get("user_input") or state.get("question") or "").strip()
        trace = list(state.get("trace") or [])
        trace.append("input_received")
        metadata = dict(state.get("metadata") or {})
        metadata["question_length"] = len(raw_question)
        memory = state.get("memory") or {}
        history = list(memory.get("history") or [])

        contextual_question = raw_question
        context_lines: List[str] = []

        if memory:
            metadata["has_memory"] = True
            last_question = memory.get("last_question")
            last_answer = memory.get("last_answer")
            if last_question and last_answer:
                context_lines.append(f"Câu hỏi trước: {last_question}")
                context_lines.append(f"Trả lời trước: {last_answer}")
            elif last_question:
                context_lines.append(f"Câu hỏi trước: {last_question}")

        if history:
            metadata["memory_history_length"] = len(history)
            recent_turns = history[-3:]
            formatted_turns = [
                f"- Q: {turn.get('question')} | A: {turn.get('answer')}"
                for turn in recent_turns
                if turn.get("question") and turn.get("answer")
            ]
            if formatted_turns:
                context_lines.append("Các trao đổi gần đây:\n" + "\n".join(formatted_turns))

        if context_lines and raw_question:
            contextual_question = (
                "Dựa vào ngữ cảnh trước đó, trả lời câu hỏi mới.\n"
                + "\n".join(context_lines)
                + f"\n\nCâu hỏi hiện tại: {raw_question}"
            )
            metadata["memory_context_added"] = True

        metadata["original_question"] = raw_question
        return {
            "question": contextual_question,
            "original_question": raw_question,
            "trace": trace,
            "metadata": metadata,
            "memory": memory,
        }

    async def _llm_route(
        self, state: InternalChatState, config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        question = state.get("question", "")
        trace = list(state.get("trace") or [])
        metadata = dict(state.get("metadata") or {})
        errors = list(state.get("errors") or [])

        if not question:
            errors.append("No question provided for routing.")
            trace.append("llm_route:missing_question")
            return {"errors": errors, "trace": trace}

        system_prompt = (
            "Bạn là bộ định tuyến nội bộ. Phân loại câu hỏi vào các nhóm: "
            "'policy' (nội quy, chính sách), "
            "'process' (quy trình, thủ tục), "
            "'hr' (nhân sự, liên hệ). "
            "Đầu ra là JSON với các trường intent, preferred_tool, reason."
        )
        user_prompt = f"Câu hỏi: {question}\nJSON:"
        try:
            raw_response = await self.chatbot.ask(
                messages=[{"role": "user", "content": user_prompt}],
                system_msg=system_prompt,
            )
            cleaned = raw_response.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.strip("`")
                if "\n" in cleaned:
                    cleaned = cleaned.split("\n", 1)[1]
            parsed = json.loads(cleaned)

            intent = str(parsed.get("intent", "")).lower().strip()
            preferred_tool = str(parsed.get("preferred_tool", "")).strip()
            reason = str(parsed.get("reason", ""))

            trace.append(f"llm_route:{intent or 'unknown'}")
            metadata["llm_reason"] = reason

            if intent in {"policy", "process", "hr"}:
                metadata["preferred_tool"] = preferred_tool
                return {
                    "intent": intent,
                    "metadata": metadata,
                    "trace": trace,
                }
            trace.append("llm_route:fallback")
            return {"trace": trace, "metadata": metadata}
        except Exception as exc:  # pragma: no cover
            logger.warning("LLM routing failed: %s", exc)
            errors.append(f"LLM routing error: {exc}")
            trace.append("llm_route:error")
            return {"errors": errors, "trace": trace, "metadata": metadata}

    async def _keyword_route(
        self, state: InternalChatState, config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        question = state.get("question", "").lower()
        trace = list(state.get("trace") or [])
        metadata = dict(state.get("metadata") or {})

        policy_keywords = {"policy", "nội quy", "quy định", "giờ làm", "cuối tuần", "làm thêm"}
        process_keywords = {"quy trình", "process", "xin nghỉ", "onboarding", "workflow"}
        hr_keywords = {"nhân sự", "liên hệ", "phòng ban", "hr", "email", "số điện thoại"}

        scores = {
            "policy": sum(1 for k in policy_keywords if k in question),
            "process": sum(1 for k in process_keywords if k in question),
            "hr": sum(1 for k in hr_keywords if k in question),
        }
        intent = max(scores, key=scores.get)
        metadata["keyword_scores"] = scores
        metadata["routing_reason"] = "keyword_classifier"
        trace.append(f"keyword_route:{intent}")
        return {"intent": intent, "metadata": metadata, "trace": trace}

    async def _policy_context(
        self, state: InternalChatState, config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        return await self._call_tool("policy_lookup", state)

    async def _process_context(
        self, state: InternalChatState, config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        return await self._call_tool("process_guide", state)

    async def _hr_context(
        self, state: InternalChatState, config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        return await self._call_tool("hr_directory", state)

    async def _call_tool(self, tool_name: str, state: InternalChatState) -> Dict[str, Any]:
        question = state.get("question", "")
        trace = list(state.get("trace") or [])
        metadata = dict(state.get("metadata") or {})
        errors = list(state.get("errors") or [])

        tool = self.tool_manager.tool_map.get(tool_name)
        if not tool:
            errors.append(f"Tool '{tool_name}' không tồn tại.")
            trace.append(f"{tool_name}:missing")
            return {"errors": errors, "trace": trace, "metadata": metadata}

        try:
            if tool_name == "hr_directory":
                result = await tool.execute(employee=question)
                trace.append("hr_directory:success")
                metadata.setdefault("tool_calls", []).append(tool_name)
                return {"hr_results": result, "trace": trace, "metadata": metadata}

            if tool_name == "policy_lookup":
                result = await tool.execute(query=question, limit=5)
                trace.append("policy_lookup:success")
                metadata.setdefault("tool_calls", []).append(tool_name)
                return {
                    "policy_results": result.get("results", []),
                    "trace": trace,
                    "metadata": metadata,
                }

            if tool_name == "process_guide":
                result = await tool.execute(query=question, limit=5)
                trace.append("process_guide:success")
                metadata.setdefault("tool_calls", []).append(tool_name)
                return {
                    "process_results": result.get("results", []),
                    "trace": trace,
                    "metadata": metadata,
                }

            trace.append(f"{tool_name}:unsupported")
            return {"trace": trace, "metadata": metadata}
        except Exception as exc:  # pragma: no cover
            logger.error("Tool %s failed: %s", tool_name, exc)
            errors.append(f"Tool '{tool_name}' lỗi: {exc}")
            trace.append(f"{tool_name}:error")
            return {"errors": errors, "trace": trace, "metadata": metadata}

    async def _agent_delegate(
        self, state: InternalChatState, config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        intent = state.get("intent", "policy")
        policy_results = state.get("policy_results") or []
        process_results = state.get("process_results") or []
        hr_results = state.get("hr_results") or {}
        memory = state.get("memory") or {}
        trace = list(state.get("trace") or [])

        context_sections: List[str] = []
        memory_lines: List[str] = []
        if isinstance(memory, dict):
            if memory.get("last_question"):
                memory_lines.append(f"- Câu hỏi trước: {memory['last_question']}")
            if memory.get("last_intent"):
                memory_lines.append(f"- Ý định trước: {memory['last_intent']}")
            if memory.get("last_answer"):
                memory_lines.append(f"- Trả lời trước: {memory['last_answer']}")
        if memory_lines:
            context_sections.append("Thông tin trước đó:\n" + "\n".join(memory_lines))
        if policy_results:
            lines = [
                f"- {item.get('title', 'Chính sách')}:\n  {item.get('summary') or item.get('content')}"
                for item in policy_results
            ]
            context_sections.append("Chính sách liên quan:\n" + "\n".join(lines))

        if process_results:
            lines = [
                f"- {item.get('title', 'Quy trình')}:\n  {item.get('summary') or item.get('content')}"
                for item in process_results
            ]
            context_sections.append("Quy trình liên quan:\n" + "\n".join(lines))

        if hr_results and isinstance(hr_results, dict):
            employees = hr_results.get("results", {}).get("employees") or []
            if employees:
                lines = [f"- {emp.get('name')} ({emp.get('title')}): {emp.get('email')}" for emp in employees]
                context_sections.append("Nhân sự liên quan:\n" + "\n".join(lines))

        context_text = "\n\n".join(context_sections) if context_sections else "Không tìm thấy tài liệu phù hợp."

        system_prompt = (
            "Bạn là trợ lý nội bộ của công ty NeoSpoon. "
            "Hãy sử dụng thông tin trong phần ngữ cảnh để trả lời câu hỏi một cách rõ ràng, "
            "liệt kê các chính sách/quy trình có liên quan và hướng dẫn nhân viên bước tiếp theo."
        )
        user_prompt = (
            f"Câu hỏi: {state.get('original_question', state.get('question', ''))}\n\n"
            f"Ý định: {intent}\n\n"
            f"Ngữ cảnh:\n{context_text}\n\n"
            "Trả lời bằng tiếng Việt, súc tích nhưng đầy đủ, và đề xuất tài liệu hoặc liên hệ phù hợp."
        )

        try:
            response = await self.chatbot.ask(
                messages=[{"role": "user", "content": user_prompt}],
                system_msg=system_prompt,
            )
            trace.append("agent_delegate:llm_success")
            return {"agent_response": response, "trace": trace}
        except Exception as exc:  # pragma: no cover
            logger.error("Agent delegate failed: %s", exc)
            trace.append("agent_delegate:error")
            return {
                "agent_response": "Xin lỗi, tôi đang gặp sự cố khi tổng hợp câu trả lời.",
                "trace": trace,
            }

    async def _finalize(
        self, state: InternalChatState, config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        trace = list(state.get("trace") or [])
        trace.append("finalized")
        answer = state.get("agent_response") or "Xin lỗi, tôi chưa thể trả lời câu hỏi này."
        return {"final_answer": answer, "trace": trace}

    # ------------------------------------------------------------------
    # Routing helpers
    # ------------------------------------------------------------------

    def _route_after_llm(self, state: InternalChatState) -> str:
        intent = state.get("intent")
        if intent in {"policy", "process", "hr"}:
            return intent
        return "fallback"

    def _route_after_keywords(self, state: InternalChatState) -> str:
        intent = state.get("intent")
        if intent in {"policy", "process", "hr"}:
            return intent
        return "default"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(self, question: str, session_id: Optional[str] = None) -> InternalChatState:
        session_id = session_id or os.getenv("CHAT_SESSION_ID", "default")

        initial_state: InternalChatState = {"user_input": question, "trace": []}
        loaded_memory: Dict[str, Any] = {}

        try:
            intent, inferred_state = await self.api.build_initial_state(question)
            if inferred_state:
                initial_state.update(inferred_state)
                metadata = initial_state.setdefault("metadata", {})
                metadata.setdefault("initial_intent", intent.category)
        except Exception as exc:  # pragma: no cover
            logger.warning("State builder failed: %s", exc)

        try:
            memory_context = await self.api.memory_manager.load_context(session_id)
            if memory_context:
                loaded_memory = dict(memory_context)
                initial_state["memory"] = loaded_memory
        except Exception as exc:  # pragma: no cover
            logger.debug("Memory load skipped: %s", exc)

        result = await self.compiled_graph.invoke(initial_state)

        history: List[Dict[str, Any]] = list(loaded_memory.get("history") or [])
        history.append(
            {
                "question": question,
                "answer": result.get("final_answer"),
                "intent": result.get("intent"),
            }
        )
        if len(history) > 10:
            history = history[-10:]

        try:
            await self.api.memory_manager.update_context(
                session_id,
                {
                    "last_question": question,
                    "last_answer": result.get("final_answer"),
                    "last_intent": result.get("intent"),
                    "history": history,
                },
            )
        except Exception as exc:  # pragma: no cover
            logger.debug("Memory update skipped: %s", exc)

        return result

    async def stream(self, question: str, session_id: Optional[str] = None):
        session_id = session_id or os.getenv("CHAT_SESSION_ID", "default")
        initial_state: InternalChatState = {"user_input": question, "trace": []}

        try:
            intent, inferred_state = await self.api.build_initial_state(question)
            if inferred_state:
                initial_state.update(inferred_state)
                metadata = initial_state.setdefault("metadata", {})
                metadata.setdefault("initial_intent", intent.category)
        except Exception as exc:  # pragma: no cover
            logger.warning("State builder failed: %s", exc)

        try:
            memory_context = await self.api.memory_manager.load_context(session_id)
            if memory_context:
                initial_state["memory"] = memory_context
        except Exception as exc:  # pragma: no cover
            logger.debug("Memory load skipped: %s", exc)

        async for update in self.compiled_graph.stream(initial_state):
            yield update

    # ------------------------------------------------------------------
    # Utilities
    # ------------------------------------------------------------------

    def _build_chatbot(self) -> ChatBot:
        provider = os.getenv("LLM_PROVIDER", "gemini")
        model = os.getenv("LLM_MODEL", "gemini-2.0-flash")
        logger.info("Using ChatBot provider=%s model=%s", provider, model)
        return ChatBot(llm_provider=provider, model_name=model)


async def demo(question: str) -> None:
    agent = InternalGraphAgent()
    result = await agent.run(question, session_id="demo")
    print("=== Trace ===")
    for step in result.get("trace", []):
        print(" •", step)
    print("\n=== Answer ===")
    print(result.get("final_answer"))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(demo("Công ty có làm việc thứ bảy không?"))

