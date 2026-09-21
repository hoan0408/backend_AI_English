# AI English Learning Platform

Dự án ứng dụng học tiếng Anh thông minh tích hợp AI (Chẩn đoán phát âm giọng nói, Chấm chữa bài viết luận, Chatbot đàm thoại nhập vai).

## Cấu trúc thư mục

```
ai-pronunciation-core/
├── backend/                  # FastAPI Backend API & AI Engines
│   ├── app/                  # Mã nguồn ứng dụng (Models, Schemas, Endpoints, Services)
│   ├── static/               # File tĩnh (Âm thanh bài học .mp3, icons...)
│   │   └── audio/lessons/    # 34 file giọng đọc mẫu người bản xứ
│   ├── .env                  # Cấu hình môi trường (Database, API Keys)
│   ├── run.py                # Script khởi chạy server FastAPI
│   ├── demo_audio.py         # Script kiểm tra file âm thanh nhanh
│   ├── generate_audio_lessons.py # Tự động tạo giọng đọc bản xứ từ CSDL
│   └── requirements.txt      # Thư viện Python phụ thuộc
│
└── frontend/                 # Ứng dụng Giao diện người dùng (Web / Mobile)
```

## Khởi chạy Backend

1. Di chuyển vào thư mục `backend`:
   ```bash
   cd backend
   ```
2. Cài đặt thư viện:
   ```bash
   pip install -r requirements.txt
   ```
3. Chạy Server:
   ```bash
   python run.py
   ```
4. Truy cập tài liệu tương tác API Swagger UI:
   👉 **http://127.0.0.1:8000/docs**

