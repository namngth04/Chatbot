# Demo Project

Project demo sử dụng `spoon-core` như một dependency.

## Cấu trúc

```
demo/
├── .venv/              # Virtual environment (không commit lên git)
├── spoon-core/         # Spoon-core library (giữ nguyên, không chỉnh sửa)
├── src/                # Code của bạn ở đây
├── examples/           # Ví dụ sử dụng
└── README.md           # File này
```

## Setup

1. **Kích hoạt môi trường ảo:**
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

2. **Spoon-core đã được cài đặt ở chế độ editable:**
   - Có thể import `spoon_ai` từ bất kỳ đâu
   - Thay đổi trong `spoon-core` sẽ tự động cập nhật (nhưng không nên chỉnh sửa)

## Sử dụng

Import và sử dụng `spoon_ai` như bình thường:

```python
from spoon_ai.agents.toolcall import ToolCallAgent
from spoon_ai.tools import ToolManager
from spoon_ai.chat import ChatBot
```

## Lưu ý

- **Không chỉnh sửa** code trong `spoon-core/`
- Tất cả code của bạn đặt ở thư mục `demo/` (ngoài `spoon-core/`)
- `spoon-core` chỉ là dependency/library

