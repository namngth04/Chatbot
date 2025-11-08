# -*- coding: utf-8 -*-
import asyncio
from pprint import pprint
from src.agents.internal import InternalGraphAgent

async def main():
    agent = InternalGraphAgent()
    result = await agent.run("Nghỉ phép làm như nào?", session_id="debug")
    pprint({k: result.get(k) for k in ("trace", "intent", "policy_results", "process_results", "final_answer")})

asyncio.run(main())
