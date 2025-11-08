# Internal Policy Chatbot

Chatbot nội bộ giúp nhân viên NeoSpoon tra cứu chính sách – quy trình – nhân sự. Dự án minh hoạ khả năng kết hợp **SpoonAI StateGraph**, **MCP server** và **Gemini** với giao diện SSE/React.

---

## 1. Kiến trúc & Công nghệ chính

| Thành phần            | Công nghệ | Mô tả |
|----------------------|-----------|-------|
| Điều phối tác vụ     | `SpoonAI StateGraph` + `HighLevelGraphAPI` | Khai báo luồng `prepare_input → llm_route → policy/process/hr_context → agent_delegate → finalize`, có memory cho từng session. |
| LLM & Memory         | `spoon_ai.chat.ChatBot` (Gemini) + memory manager | Ghi nhớ câu hỏi/đáp gần nhất, trả lời dựa trên dữ liệu MCP. |
| MCP server           | `FastMCP` + `SpoonAI BaseTool` | Expose 3 tool: `policy_lookup`, `process_guide`, `hr_directory`. |
| API streaming        | `FastAPI` + `StreamingResponse` (SSE) | Endpoint `/chat/stream` stream tiến trình đến web. |
| Frontend             | `Vite + React + TypeScript` | UI chat đơn giản, cập nhật streaming theo từng câu trả lời. |
| Dữ liệu              | Markdown/JSON + `scripts/ingest_raw.py` | Chuyển đổi từ `data/raw/` sang dữ liệu chuẩn hoá và index JSON. |

Sơ đồ tắt:

```
Web UI ──SSE──> FastAPI (/chat/stream) ──invoke──> InternalGraphAgent
InternalGraphAgent ──tool──> MCP server (policy/process/hr) ──đọc──> data/index.json
InternalGraphAgent ──Gemini──> ChatBot (StateGraph ghi nhớ & tổng hợp) ──> trả kết quả
```

---

## 2. Chuẩn bị môi trường

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Cài Spoon core và project
pip install -e spoon-core
pip install -e .
```

### Cấu hình LLM

SpoonAI ưu tiên đọc `config.json`. Repo đã có cấu hình mẫu:

```json
{
  "providers": {
    "gemini": {
      "api_key": "${GEMINI_API_KEY}",
      "model": "gemini-2.0-flash"
    }
  },
  "llm_settings": {
    "default_provider": "gemini",
    "fallback_chain": ["gemini"]
  }
}
```

Thiết lập biến môi trường:

```powershell
$env:GEMINI_API_KEY = "your-gemini-api-key"
```

UI sử dụng biến `VITE_API_BASE`:

```powershell
$env:VITE_API_BASE = "http://localhost:8000"
```

---

## 3. Dữ liệu và ingest

Theo dõi thư mục:

- `data/raw/` – input gốc (`.txt`, `.docx`, `.json`).
- `scripts/ingest_raw.py` – chuyển đổi và cập nhật `data/index.json`.

Chạy mỗi khi bạn thêm/sửa raw data:

```powershell
python scripts/ingest_raw.py
```

Script sẽ:

1. Chuẩn hoá nội dung thành Markdown/JSON trong `data/policies`, `data/processes`, `data/hr`.
2. Cập nhật metadata (id, title, category, path, version) vào `data/index.json`.

---

## 4. MCP server & tool nội bộ

- Mã nguồn: `src/mcp/server.py`, `src/tools/internal_tools.py`, `src/tools/repository.py`.
- Tool danh sách:
  - `policy_lookup`: tra cứu Markdown chính sách.
  - `process_guide`: tra cứu quy trình.
  - `hr_directory`: tìm nhân sự/phòng ban trong JSON.
- MCP server đăng ký tool với FastMCP (transport SSE).

Chạy thử MCP server (nếu cần đứng độc lập):

```powershell
python -m src.mcp.server
```

> Khi chạy chatbot (CLI/Web) bạn chỉ cần đảm bảo project đang nằm trong môi trường chứa `spoon-core`; các tool được gọi nội bộ qua `ToolManager`.

---

## 5. Agent & StateGraph

File chính: `src/agents/internal.py`. Luồng hoạt động:

1. **prepare_input**: đọc câu hỏi, nạp memory trước đó.
2. **llm_route**: dùng Gemini phân loại intent (`policy`, `process`, `hr`, fallback).
3. **keyword_route**: fallback phân loại dựa trên từ khoá.
4. **policy/process/hr_context**: gọi MCP tool tương ứng, lấy dữ liệu liên quan.
5. **agent_delegate**: dựng prompt tổng hợp, lấy câu trả lời cuối cùng từ Gemini.
6. **finalize**: trả về `final_answer` + trace.

Memory được lưu theo `session_id`. CLI và web đều truyền chuỗi session để duy trì hội thoại.

---

## 6. Chạy demo end-to-end

### 6.1 Backend SSE

```powershell
python -m src.app serve --host 0.0.0.0 --port 8000 --reload
```

FastAPI exposé:
- `GET /healthz`
- `POST /chat`
- `GET /chat/stream?question=...&session_id=...`

### 6.2 Web UI

```powershell
cd web
npm install
npm run dev
# mặc định chạy tại http://localhost:5173
```

UI sẽ:
- Gửi request SSE tới `/chat/stream`.
- Hiển thị tin nhắn người dùng và câu trả lời (mỗi câu hỏi có placeholder “Đang tổng hợp…” trước khi có dữ liệu).
- Không còn trace hiển thị, thích hợp cho demo.

### 6.3 CLI (tuỳ chọn)

```powershell
python -m src.app chat "Tôi có phải làm việc thứ bảy không?"
python -m src.app chat "Quy trình onboarding" --no-stream
python -m src.app chat "Ai là trưởng phòng HR?" --session demo
```

CLI sử dụng cùng StateGraph và memory với web.

---

## 7. Luồng demo gợi ý

1. **Chuẩn bị dữ liệu**: chạy `python scripts/ingest_raw.py` (nếu mới clone).
2. **Cấu hình**: đảm bảo `config.json` + `.env` có `GEMINI_API_KEY`, `VITE_API_BASE`.
3. **Khởi động backend**: `python -m src.app serve --reload`.
4. **Mở web**: `npm run dev` → mở `http://localhost:5173`.
5. **Demo kịch bản**:
   - Hỏi “Tôi có phải làm việc thứ bảy không?” (intent `policy`).
   - Hỏi tiếp “Quy trình xin nghỉ phép” (intent `process`).
   - Nếu muốn, yêu cầu thông tin nhân sự: “Liên hệ phòng HR thế nào?”.
6. **Quan sát backend**: log `GET /chat/stream` + trace (trong console server) để giải thích StateGraph.

---

## 8. Kiểm thử

```powershell
pytest
```

- `tests/test_repository.py`: load/search dữ liệu.
- `tests/test_tools.py`: đảm bảo tool MCP trả kết quả hợp lệ.
- `tests/test_internal_agent.py`: mock ChatBot để kiểm định StateGraph.

---

## 9. Mở rộng

- Bổ sung provider khác bằng cách mở rộng `config.json` (`fallback_chain` openai/anthropic).
- Thêm tool MCP mới (Jira, Confluence, SharePoint).
- Thêm auth/token cho SSE hoặc UI.
- Ghi log truy vấn (ví dụ log vào DB) để phân tích KPI.
