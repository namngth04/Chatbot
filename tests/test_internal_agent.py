import types

import pytest

from src.agents.internal import InternalGraphAgent


class StubChatBot:
    async def ask(self, messages, system_msg=None, **kwargs):
        if system_msg and "bộ định tuyến" in system_msg.lower():
            return '{"intent": "policy", "preferred_tool": "policy_lookup", "reason": "stub"}'
        return "Stub answer dựa trên chính sách phù hợp."


@pytest.mark.asyncio
async def test_internal_agent_returns_stub_answer(monkeypatch):
    monkeypatch.setattr(InternalGraphAgent, "_build_chatbot", lambda self: StubChatBot())
    agent = InternalGraphAgent()

    async def fake_build_initial_state(self, query: str, user_name: str = "User"):
        class StubIntent:
            category = "policy"
            confidence = 1.0
            metadata = {}

        return StubIntent(), {}

    agent.api.build_initial_state = types.MethodType(fake_build_initial_state, agent.api)

    result = await agent.run("Giờ làm việc thế nào?", session_id="pytest")

    assert result["final_answer"].startswith("Stub answer"), "Agent should return stub response"
    assert result["trace"], "Trace should not be empty"
    assert result["trace"][-1] == "finalized"

