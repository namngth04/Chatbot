# Chatbot Demo Project

Project demo sử dụng `spoon-core` để xây dựng chatbot và AI agents.

## 🚀 Tính năng

- Sử dụng `spoon-core` framework để tạo AI agents
- Hỗ trợ nhiều LLM providers (Gemini, OpenAI, Anthropic, DeepSeek)
- Tool calling và function calling
- Custom tools và agents

## 📁 Cấu trúc Project

```
demo/
├── .venv/              # Virtual environment (không commit)
├── spoon-core/         # Spoon-core library
├── src/                # Source code chính
├── examples/           # Ví dụ sử dụng
│   └── my_example.py   # Ví dụ agent với custom tool
└── README.md
```

## 🛠️ Setup

### 1. Clone repository

```bash
git clone https://github.com/namngth04/Chatbot.git
cd Chatbot
```

### 2. Tạo virtual environment

```powershell
# Windows
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Linux/Mac
python -m venv .venv
source .venv/bin/activate
```

### 3. Cài đặt dependencies

```powershell
cd spoon-core
pip install -e .
cd ..
```

### 4. Cấu hình environment variables

Tạo file `.env` trong thư mục root:

```env
# Gemini API Key
GEMINI_API_KEY=your_gemini_api_key

# OpenAI API Key (nếu dùng)
OPENAI_API_KEY=your_openai_api_key

# Anthropic API Key (nếu dùng)
ANTHROPIC_API_KEY=your_anthropic_api_key
```

## 💻 Sử dụng

### Chạy ví dụ

```powershell
# Kích hoạt môi trường
.\.venv\Scripts\Activate.ps1

# Chạy ví dụ
python examples/my_example.py
```

### Tạo Agent của riêng bạn

```python
from spoon_ai.agents.toolcall import ToolCallAgent
from spoon_ai.tools import ToolManager
from spoon_ai.tools.base import BaseTool
from spoon_ai.chat import ChatBot
from pydantic import Field
import asyncio

# Tạo custom tool
class MyTool(BaseTool):
    name: str = "my_tool"
    description: str = "My custom tool"
    parameters: dict = {
        "type": "object",
        "properties": {
            "input": {"type": "string"}
        },
        "required": ["input"]
    }
    
    async def execute(self, input: str) -> str:
        return f"Processed: {input}"

# Tạo agent
class MyAgent(ToolCallAgent):
    name: str = "my_agent"
    system_prompt: str = "You are a helpful assistant"
    available_tools: ToolManager = Field(
        default_factory=lambda: ToolManager([MyTool()])
    )

# Sử dụng
async def main():
    agent = MyAgent(
        llm=ChatBot(
            llm_provider="gemini",
            model_name="gemini-2.5-flash"
        )
    )
    response = await agent.run("Your question here")
    print(response)

asyncio.run(main())
```

## 📚 Tài liệu

- [Spoon-core Documentation](spoon-core/doc/)
- [Agent Guide](spoon-core/doc/agent.md)
- [Configuration Guide](spoon-core/doc/configuration.md)

## 🔧 Cấu hình IDE

Project đã được cấu hình sẵn cho:
- VS Code / Cursor
- Pyright / Pylance
- Python path tự động nhận diện `spoon-core`

## 📝 Lưu ý

- **Không chỉnh sửa** code trong `spoon-core/` (giữ nguyên)
- Tất cả code của bạn đặt ở `src/` hoặc `examples/`
- `.venv/` đã được ignore, không commit lên git

## 📄 License

Xem LICENSE trong `spoon-core/LICENSE`

## 🤝 Đóng góp

1. Fork repository
2. Tạo feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to branch (`git push origin feature/AmazingFeature`)
5. Mở Pull Request
