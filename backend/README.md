# AI English Learning Backend Core

Hệ thống Backend hỗ trợ học tiếng Anh thông minh được xây dựng bằng **FastAPI**, tích hợp mô hình AI chuyển đổi giọng nói & phiên âm chuẩn (**Faster-Whisper**, **G2P-en**, **Librosa**) cùng mô hình ngôn ngữ lớn (**Google Gemini 3.6 Flash / OpenAI**) và cơ sở dữ liệu **MySQL**.

---

## 🌟 Tính Năng Chính

1. **Structured Curriculum & Onboarding**:
   - Phân cấp trình độ học viên (`Beginner`, `Intermediate`, `Advanced`).
   - Quản lý cây bài học phân tầng: `Topics` $\rightarrow$ `Lessons` (SPEAKING/WRITING) $\rightarrow$ `Lesson Contents` (câu mẫu, phiên âm IPA, dịch nghĩa).
   - Xác thực người dùng bằng JWT Token và mật khẩu mã hóa Bcrypt.

2. **Real-time Pronunciation Diagnostic (AI)**:
   - Nhận diện giọng nói từ file ghi âm bằng **Faster-Whisper**.
   - Chuyển đổi ngữ âm tự động sang IPA chuẩn bằng **G2P-en**.
   - Phân tích cao độ trung bình $F_0$ bằng **Librosa**.
   - Chẩn đoán chi tiết từng từ: Tô màu Xanh (`CORRECT`) hoặc Đỏ (`INCORRECT`), chỉ rõ loại lỗi phát âm.

3. **Writing Assessment & Grammar Correction (GEC)**:
   - Chấm điểm bài viết 0-100 và dự đoán **IELTS Writing Band**.
   - Bóc tách chi tiết các lỗi: Ngữ pháp, Chính tả, Viết hoa, Dấu câu kèm giải thích tiếng Việt.
   - Gợi ý từ vựng nâng cao và phiên bản viết lại hoàn thiện tự nhiên.

4. **Roleplay AI Chatbot**:
   - Luyện tập giao tiếp đóng vai theo 4 kịch bản thực tế: Phỏng vấn xin việc, Đặt phòng khách sạn, Gọi món nhà hàng, Hội thoại bạn bè.
   - AI Bot phản hồi nhập vai thông minh theo ngữ cảnh và tính điểm lưu loát (`fluency_score`).

5. **Progress Tracking & Student Dashboard**:
   - Thống kê toàn diện tiến độ của học viên (điểm phát âm TB, điểm viết TB, điểm fluency và timeline hoạt động).

6. **English Dictionary & IPA Search**:
   - Tra cứu từ điển Anh - Việt theo từ vựng hoặc nghĩa, hiển thị phiên âm IPA, từ loại, định nghĩa Anh - Việt, ví dụ và phát âm.
   - Tự động lưu lịch sử tra cứu của học viên.

7. **Flashcards & Spaced Repetition (SRS)**:
   - Quản lý bộ thẻ Flashcard (theo bài học hoặc bộ thẻ cá nhân).
   - Thuật toán lặp lại ngắt quãng (Leitner Spaced Repetition System - Box 1 -> 5) giúp ghi nhớ từ vựng lâu dài.

8. **Quizzes & Automated Assessment**:
   - Đề thi trắc nghiệm, điền từ, nghe audio liên kết với bài học và chủ đề.
   - Hệ thống tự động chấm điểm tức thì (thang 100), đánh giá Đạt/Chưa đạt và cung cấp lời giải thích chi tiết (`explanation`).
   - Lưu trữ lịch sử tất cả các lần làm bài kiểm tra (`attempts`).

---

## 🚀 Cài Đặt & Khởi Chạy

### 1. Cài đặt các thư viện phụ thuộc

Dùng **Python 3.12** và chạy các lệnh sau trong thư mục `backend` (PowerShell):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Nếu `py -3.12` không tìm thấy Python, hãy cài Python 3.12 trước khi tạo môi trường.
Bộ chấm phát âm dùng `torchaudio.pipelines.MMS_FA` và forced alignment, vì vậy
`torch` và `torchaudio` được cố định cùng phiên bản **2.8.0**. Phiên bản này hỗ trợ
Python 3.9–3.13, không hỗ trợ Python 3.14. TorchAudio 2.9 trở lên đã gỡ API forced
alignment, nên chỉ cài `torchaudio` mới nhất sẽ không giải quyết được đầy đủ lỗi.
Tham khảo [bảng tương thích](https://docs.pytorch.org/audio/2.8/installation.html)
và [thông báo gỡ API](https://docs.pytorch.org/audio/stable/).

Kiểm tra thư viện sau khi cài:

```powershell
.\.venv\Scripts\python.exe -c "import torch, torchaudio; print(torch.__version__, torchaudio.__version__); print(torchaudio.pipelines.MMS_FA); assert hasattr(torchaudio.functional, 'forced_align')"
```

### 2. Cấu hình biến môi trường
Tạo file `.env` từ `.env.example`:
```bash
cp .env.example .env
```
Điền các thông số kết nối Database MySQL và `GEMINI_API_KEY` (hoặc `OPENAI_API_KEY`).

### 3. Khởi chạy Server

Khởi tạo bảng tiến độ học tập mới (chạy lặp an toàn, không thay đổi bảng cũ):
```bash
.\.venv\Scripts\python.exe migrate_learning_state.py
```

```bash
.\.venv\Scripts\python.exe run.py
```
Truy cập tài liệu API tương tác trực tiếp (Swagger UI):
👉 **http://127.0.0.1:8000/docs**

