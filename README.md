# 🤖 Chatbot Nội Bộ Công Ty

Chatbot nội bộ công ty sử dụng Spoon AI framework với khả năng trả lời câu hỏi từ tài liệu.

## 🚀 Tính Năng

- **Quản trị viên**: Đăng nhập, quản lý người dùng, upload/quản lý tài liệu
- **Nhân viên**: Đăng nhập, chat với bot, xem lịch sử chat
- **Chatbot**: RAG từ tài liệu, lưu conversation history
- **Tài liệu**: Hỗ trợ 9 loại (Policies, Processes, Guidelines, Company Info, Forms, Training, Announcements, Technical Docs, Support Resources)

## 📋 Yêu Cầu

- Python 3.10+
- PostgreSQL 12+
- pgAdmin (đã cài đặt)

## 🛠️ Cài Đặt

### 1. Clone repository

```bash
git clone <repository-url>
cd chatbot-internal
```

### 2. Tạo virtual environment

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# hoặc
venv\Scripts\activate  # Windows
```

### 3. Cài đặt dependencies

```bash
pip install -r requirements.txt
```

### 4. Cài đặt Spoon AI

```bash
cd spoon-core
pip install -e .
cd ..
```

### 5. Tạo database

1. Mở pgAdmin
2. Tạo database mới: `chatbot_db`
3. Lấy connection string và thêm vào `.env`:
   ```
   DATABASE_URL=postgresql://postgres:your_password@localhost:5432/chatbot_db
   ```

### 6. Tạo file .env

```bash
cp .env.example .env
```

Sau đó chỉnh sửa `.env` với thông tin của bạn:
- `GEMINI_API_KEY`: Gemini API key
- `DATABASE_URL`: PostgreSQL connection string
- `JWT_SECRET_KEY`: JWT secret key (tạo random string)

### 7. Chạy migrations

```bash
alembic upgrade head
```

### 8. Tạo admin user

```bash
python scripts/create_admin.py
```

### 9. Chạy ứng dụng

```bash
uvicorn app.main:app --reload
```

### 10. Truy cập API documentation

Mở browser: http://localhost:8000/docs

## 📁 Cấu Trúc Project

```
app/
├── api/                 # API routes
├── models/             # Database models
├── services/           # Business logic
├── core/               # Core configuration
├── utils/              # Utility functions
scripts/                # Helper scripts
tests/                  # Test files
```

## 🔑 Environment Variables

Xem `.env.example` để biết các biến môi trường cần thiết.

## 📝 API Documentation

API documentation tự động có sẵn tại: http://localhost:8000/docs

## 🧪 Testing

```bash
pytest
```

## 📚 Tài Liệu

- [Giai Đoạn Dự Án](./GIAI_DOAN_DU_AN.md)
- [Thực Hiện Dự Án](./THUC_HIEN_DU_AN.md)
- [Sản Phẩm Cuối Cùng](./SAN_PHAM_CUOI_CUNG.md)

## 🤝 Đóng Góp

1. Fork repository
2. Tạo feature branch
3. Commit changes
4. Push to branch
5. Create Pull Request

## 📄 License

MIT License

