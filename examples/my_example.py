"""
Ví dụ sử dụng spoon_ai trong project demo
"""
from spoon_ai.agents.toolcall import ToolCallAgent
from spoon_ai.tools import ToolManager
from spoon_ai.tools.base import BaseTool
from spoon_ai.chat import ChatBot
from pydantic import Field
from dotenv import load_dotenv
import asyncio

load_dotenv(override=True)


# Tạo tool của riêng bạn
class MyCustomTool(BaseTool):
    """Custom Tool Example"""
    name: str = "my_custom_tool"
    description: str = "A custom tool for demonstration"
    parameters: dict = {
        "type": "object",
        "properties": {
            "input": {
                "type": "string",
                "description": "Input string"
            }
        },
        "required": ["input"]
    }

    async def execute(self, input: str) -> str:
        return f"Processed: {input.upper()}"


# Tạo agent của riêng bạn
class MyAgent(ToolCallAgent):
    """My custom agent"""
    
    name: str = "my_agent"
    description: str = "A custom agent for demo project"
    
    system_prompt: str = """
    You are a helpful assistant with access to custom tools.
    Use the tools available to help the user.
    """
    
    available_tools: ToolManager = Field(default_factory=lambda: ToolManager([
        MyCustomTool(),
    ]))


async def main():
    print("=== My Demo Agent ===")
    
    # Tạo agent với LLM
    agent = MyAgent(
        llm=ChatBot(
            llm_provider="gemini",
            model_name="gemini-2.5-flash"
        )
    )
    
    # Reset agent state
    agent.clear()
    
    # Chạy agent
    print("\n🤖 Agent is processing...")
    response = await agent.run("Use my_custom_tool with input 'Hãy nói chào nam'")
    print(f"\n📋 Answer: {response}\n")


if __name__ == "__main__":
    asyncio.run(main())

