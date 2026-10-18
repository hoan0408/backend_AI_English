# TÀI LIỆU KIẾN TRÚC & LUỒNG LOGIC HỆ THỐNG
## AI English Learning Platform Core (FastAPI Backend)

---

## 1. TỔNG QUAN HỆ THỐNG

### 1.1. Giới thiệu dự án
**AI English Learning Platform** là hệ thống học tiếng Anh thông minh toàn diện, tích hợp trí tuệ nhân tạo (AI) và xử lý tín hiệu âm thanh kỹ thuật số (DSP) để giải quyết 4 bài toán trọng tâm:
1. **Chẩn đoán phát âm thời gian thực (Pronunciation Diagnostic AI)**: Phát hiện lỗi phát âm ở cấp độ từ và âm vị (Phoneme), đo cao độ giọng nói ($F_0$), đưa ra lời khuyên từ chuyên gia AI.
2. **Chấm và sửa lỗi viết luận (Writing Assessment & GEC)**: Bóc tách lỗi ngữ pháp, chính tả, dấu câu, gợi ý từ vựng nâng cao và dự đoán thang điểm IELTS Band.
3. **Chatbot đàm thoại nhập vai giọng nói 2 chiều (Voice-to-Voice Roleplay Chatbot)**: Luyện phản xạ giao tiếp theo các kịch bản thực tế với giọng đọc bản xứ chuẩn xác từ Neural TTS.
4. **Học tập cá nhân hóa & Thích ứng**: Từ điển thông minh tự làm giàu bằng AI, thẻ ghi nhớ Spaced Repetition (SRS - Leitner Box), đề thi trắc nghiệm chấm tự động và Dashboard tiến độ toàn diện.

### 1.2. Tech Stack Cốt Lõi
- **Ngôn ngữ & Framework**: Python 3.10+, FastAPI (Asynchronous Web Framework), Pydantic v2, Uvicorn.
- **Cơ sở dữ liệu**: MySQL 8.0 (Triển khai trên Cloud Aiven Managed Database có SSL và Connection Pooling).
- **ORM**: SQLAlchemy 2.0 (Declarative Base, Relationship Cascades, Pooled Sessions).
- **Mô hình Trí tuệ Nhân tạo (AI / LLM)**:
  - Google Gemini API (`gemini-3.5-flash-lite`, `gemini-3.6-flash`, `gemini-3.8-flash`).
  - OpenAI API (`gpt-4o-mini`).
- **Mô hình Xử lý Giọng nói & Ngữ âm (Audio & Speech AI)**:
  - **Faster-Whisper** (`base.en` int8): Nhận dạng giọng nói (Automatic Speech Recognition - ASR) với VAD Filter.
  - **G2P-en**: Chuyển đổi văn bản tiếng Anh sang chuỗi âm vị IPA (kết hợp CMUDict 130,000 từ).
  - **Librosa & Soundfile**: Xử lý tín hiệu số, cắt khoảng lặng bằng ngưỡng năng lượng (Energy Thresholding), trích xuất cao độ $F_0$ với thuật toán YIN.
  - **Edge-TTS**: Chuyển văn bản thành giọng đọc tự nhiên (Neural Voices: Jenny, Aria, Guy, Christopher...).
- **Xác thực & Bảo mật**: JWT (JSON Web Tokens - HS256), Bcrypt Password Hashing, OAuth2 Bearer.

---

## 2. KIẾN TRÚC TỔNG THỂ (SYSTEM ARCHITECTURE)

Hệ thống được thiết kế theo mô hình **Layered Architecture (Kiến trúc phân tầng)** với phân định trách nhiệm rõ ràng:

```mermaid
graph TD
    Client["Client (Web Browser / Mobile App)"] -->|HTTP / REST JSON / Multipart Audio| Main["FastAPI Application (app/main.py)"]
    
    subgraph "API Layer (app/api/v1/endpoints/)"
        AuthEP["auth.py"]
        CurriculumEP["curriculum.py"]
        PronuncEP["pronunciation.py"]
        WritingEP["writing.py"]
        ChatEP["chat.py"]
        QuizEP["quiz.py"]
        FlashcardEP["flashcard.py"]
        DictEP["dictionary.py"]
        ProgressEP["progress.py"]
        HealthEP["health.py"]
    end

    Main --> AuthEP & CurriculumEP & PronuncEP & WritingEP & ChatEP & QuizEP & FlashcardEP & DictEP & ProgressEP & HealthEP

    subgraph "Service Layer (app/services/)"
        AuthSvc["auth_service.py"]
        CurriculumSvc["curriculum_service.py"]
        PronuncSvc["pronunciation_service.py"]
        WritingSvc["writing_service.py"]
        ChatSvc["chat_service.py"]
        QuizSvc["quiz_service.py"]
        FlashcardSvc["flashcard_service.py"]
        DictSvc["dictionary_service.py"]
        ProgressSvc["progress_service.py"]
    end

    PronuncEP --> PronuncSvc
    WritingEP --> WritingSvc
    ChatEP --> ChatSvc
    QuizEP --> QuizSvc
    FlashcardEP --> FlashcardSvc
    DictEP --> DictSvc
    CurriculumEP --> CurriculumSvc
    AuthEP --> AuthSvc
    ProgressEP --> ProgressSvc

    subgraph "Core & Utilities (app/core/)"
        AudioUtils["audio_utils.py (Librosa, Soundfile, YIN Pitch)"]
        Security["security.py (JWT, Bcrypt)"]
        DBEngine["database.py (SQLAlchemy Session & Engine Pool)"]
        Config["config.py (Settings & Environment)"]
    end

    PronuncSvc --> AudioUtils
    ChatSvc --> AudioUtils
    AuthSvc --> Security
    
    subgraph "External AI & Compute Engines"
        ColabGPU["Whisper GPU Server (Colab/Cloudflare Tunnel)"]
        WhisperLocal["Faster-Whisper Local (CPU int8 Fallback)"]
        GeminiAPI["Google Gemini LLM (Flash 3.5/3.6/3.8)"]
        OpenAIAPI["OpenAI API (gpt-4o-mini Fallback)"]
        EdgeTTS["Edge Neural TTS Engine"]
        G2PEngine["G2P-en & CMUDict Engine"]
    end

    PronuncSvc --> ColabGPU
    PronuncSvc --> WhisperLocal
    PronuncSvc --> G2PEngine
    PronuncSvc --> GeminiAPI

    WritingSvc --> GeminiAPI
    WritingSvc --> OpenAIAPI

    ChatSvc --> ColabGPU & WhisperLocal
    ChatSvc --> GeminiAPI & OpenAIAPI
    ChatSvc --> EdgeTTS

    QuizSvc --> GeminiAPI
    DictSvc --> GeminiAPI

    subgraph "Persistence Layer"
        MySQL[(Aiven MySQL Database 8.0)]
        StaticStorage[("Local Static Storage: static/audio/")]
    end

    AuthSvc & CurriculumSvc & PronuncSvc & WritingSvc & ChatSvc & QuizSvc & FlashcardSvc & DictSvc & ProgressSvc --> DBEngine
    DBEngine --> MySQL
    ChatSvc & CurriculumSvc --> StaticStorage
```

---

## 3. MÔ HÌNH DỮ LIỆU & QUAN HỆ (DATABASE ERD)

Cơ sở dữ liệu gồm 14 bảng quan hệ chính được quản lý qua SQLAlchemy ORM:

```mermaid
erDiagram
    users ||--o{ practice_sessions : "has many"
    users ||--o{ writing_results : "has many"
    users ||--o{ conversations : "has many"
    users ||--o{ user_search_history : "has many"
    users ||--o{ user_flashcard_progress : "tracks"
    users ||--o{ user_quiz_attempts : "takes"

    topics ||--o{ lessons : "contains"
    topics ||--o{ quizzes : "associated with"

    lessons ||--o{ lesson_contents : "contains"
    lessons ||--o{ practice_sessions : "referenced in"
    lessons ||--o{ writing_results : "referenced in"
    lessons ||--o{ flashcard_decks : "referenced in"
    lessons ||--o{ quizzes : "referenced in"

    practice_sessions ||--o{ pronunciation_results : "has words"

    conversations ||--o{ chat_messages : "contains"

    dictionary_words ||--o{ user_search_history : "logged in"

    flashcard_decks ||--o{ flashcards : "contains"
    flashcards ||--o{ user_flashcard_progress : "progress of"

    quizzes ||--o{ quiz_questions : "contains"
    quizzes ||--o{ user_quiz_attempts : "attempted in"
    quiz_questions ||--o{ quiz_answers : "has options"
    quiz_questions ||--o{ user_quiz_details : "answered in"
    user_quiz_attempts ||--o{ user_quiz_details : "has item details"

    users {
        int id PK
        string email UK
        string password_hash
        string full_name
        enum target_level "Beginner, Intermediate, Advanced"
        string avatar_url
        datetime created_at
    }

    topics {
        int id PK
        string title
        enum level "Beginner, Intermediate, Advanced"
        text description
        string icon_url
    }

    lessons {
        int id PK
        int topic_id FK
        string title
        enum type "SPEAKING, WRITING"
        int order_index
    }

    lesson_contents {
        int id PK
        int lesson_id FK
        text target_text
        text ipa_guide
        text hint_translation
        string audio_url
    }

    practice_sessions {
        int id PK
        int user_id FK
        int lesson_id FK
        text target_text
        float overall_score
        float average_pitch
        datetime created_at
    }

    pronunciation_results {
        int id PK
        int session_id FK
        string word
        string target_ipa
        string user_ipa
        enum status "CORRECT, WEAK, INCORRECT"
        string error_type
        float start_time
        float end_time
    }

    writing_results {
        int id PK
        int user_id FK
        int lesson_id FK
        text original_text
        text corrected_text
        int overall_score
        string estimated_band
        json errors_json
        datetime created_at
    }

    conversations {
        int id PK
        int user_id FK
        string scenario_title
        float fluency_score
        datetime created_at
    }

    chat_messages {
        int id PK
        int conversation_id FK
        enum sender "user, bot"
        text message_text
        string audio_url
        datetime created_at
    }

    flashcards {
        int id PK
        int deck_id FK
        string word
        string ipa
        text meaning
        text hint_example
        string audio_url
    }

    user_flashcard_progress {
        int id PK
        int user_id FK
        int flashcard_id FK
        int box_level "1 to 5"
        int review_count
        datetime next_review_at
        enum status "LEARNING, MASTERED"
    }

    quizzes {
        int id PK
        string title
        int time_limit_minutes
        float pass_score
    }

    quiz_questions {
        int id PK
        int quiz_id FK
        text question_text
        enum question_type "MULTIPLE_CHOICE, FILL_BLANK, LISTENING"
        text explanation
    }

    user_quiz_attempts {
        int id PK
        int user_id FK
        int quiz_id FK
        float score
        int total_questions
        int correct_answers
        int time_spent_seconds
    }
```

---

## 4. CHI TIẾT CÁC LUỒNG LOGIC CỐT LÕI (CORE LOGIC FLOWS)

### 4.1. Luồng 1: Chẩn đoán & Chấm điểm Phát âm (Pronunciation Diagnostic AI)
Tệp thực thi chính: `app/services/pronunciation_service.py` & `app/core/audio_utils.py`

#### A. Sơ đồ tuần tự (Sequence Diagram)
```mermaid
sequenceDiagram
    autonumber
    actor Learner as Học viên (App / Web)
    participant API as /api/v1/pronunciation/analyze
    participant DSP as audio_utils.py
    participant STT as Faster-Whisper (GPU/CPU)
    participant G2P as G2P-en & CMUDict
    participant DB as MySQL Database
    participant AI as Gemini AI Coach

    Learner->>API: Gửi multipart/form-data (audio_file, target_text, lesson_id)
    API->>DSP: preprocess_audio_and_pitch(input_path)
    Note over DSP: 1. Đọc nhanh qua soundfile / ffmpeg pipe<br/>2. Resample 16kHz mono (soxr)<br/>3. Silence Trimming bằng Energy Threshold (<0.005s)<br/>4. Normalize âm lượng<br/>5. Trích xuất cao độ F0 bằng Librosa YIN trong RAM
    DSP-->>API: (proc_audio_path, avg_pitch_Hz)

    API->>STT: transcribe_speech(proc_audio_path)
    alt Có cấu hình WHISPER_COLAB_URL
        STT->>STT: Gửi HTTP POST sang Colab GPU Server (~0.3s)
    else Colab không khả dụng hoặc chưa cấu hình
        STT->>STT: Chạy Faster-Whisper Local (CPU int8, beam=5, vad=True)
    end
    STT-->>API: (raw_user_text, detected_words với timestamp + word prob)

    loop Đối chiếu từng từ (Word-by-word Alignment)
        API->>G2P: word_to_ipa(target_word) & word_to_ipa(spoken_word)
        Note over G2P: 1. Tra cứu CMUDict O(1) Cache<br/>2. Chạy Neural G2P nếu từ hiếm
        API->>API: Tính Phoneme Similarity bằng Levenshtein Distance
        alt Khớp từ & prob >= 0.70
            API->>API: CORRECT (#22c55e), +1.0 điểm
        alt Khớp từ nhưng prob < 0.70 hoặc Sim >= 0.65
            API->>API: WEAK (#f59e0b), +0.65 -> 0.8 điểm
        else Không khớp từ hoặc Nuốt từ
            API->>API: INCORRECT (#ef4444), 0 điểm
        end
    end
    API->>API: Tính Overall Score = (earned_points / total_words) * 100

    par Lưu dữ liệu MySQL
        API->>DB: Lưu PracticeSession & PronunciationResult (Bulk Transaction)
    and Gọi nhận xét AI Coach bất đồng bộ
        API->>AI: generate_pronunciation_coach_feedback (ThreadPoolExecutor, Gemini Flash Lite)
        AI-->>API: Phản hồi nhận xét khẩu hình / âm đuôi (Timeout 2.5s)
    end

    API-->>Learner: Trả về JSON PronunciationAnalysisResponse hoàn chỉnh
```

#### B. Thuật toán chi tiết
1. **Tiền xử lý âm thanh siêu tốc (`load_audio_fast` & `preprocess_audio_and_pitch`)**:
   - Thay vì dùng `librosa.load` thông thường mất từ 3-4 giây, hàm ưu tiên dùng `soundfile.read` cho `.wav/.ogg` (~0.005s) hoặc truyền luồng `ffmpeg stdout pipe` chuyển thẳng về 16,000 Hz Mono (~0.3s).
   - Cắt khoảng lặng đầu cuối bằng kỹ thuật vectorized numpy: tìm chỉ số mảng vượt ngưỡng $0.01 \times \text{Peak}$, giữ đệm $100\text{ms}$ ở hai đầu.
   - Chuẩn hóa biên độ: $y_{\text{norm}} = \frac{y}{\max(|y|)} \times 0.95$.
   - Tính cao độ $F_0$ ngay trên mảng RAM bằng hàm `librosa.yin` với $f_{\min}=65\text{Hz}, f_{\max}=400\text{Hz}$ (khoảng giọng người).
2. **Khớp nối ngữ âm & Tính độ tương đồng (Phoneme Similarity)**:
   - Khoảng cách hiệu chỉnh Levenshtein giữa 2 chuỗi âm vị $P_1$ và $P_2$:
     $$\text{Similarity}(P_1, P_2) = 1.0 - \frac{\text{Levenshtein}(P_1, P_2)}{\max(|P_1|, |P_2|)}$$
   - Giúp phân biệt người học đọc đúng âm nhưng yếu hơi (`WEAK`) so với sai hoàn toàn (`INCORRECT`).
3. **Cơ chế chịu lỗi Hybrid Speech-to-Text**:
   - Đọc biến môi trường động `WHISPER_COLAB_URL`. Nếu có máy chủ GPU Colab qua Cloudflare Tunnel, toàn bộ tác vụ giải mã âm thanh được xử lý trên GPU T4 siêu tốc.
   - Nếu mất mạng hoặc máy chủ Colab ngủ, hệ thống tự động fallback về mô hình local `Faster-Whisper` CPU mà không bao giờ làm gián đoạn request của người dùng.

---

### 4.2. Luồng 2: Trò chuyện Đàm thoại AI Nhập vai (Roleplay AI Chatbot)
Tệp thực thi: `app/services/chat_service.py` & `app/api/v1/endpoints/chat.py`

Hệ thống hỗ trợ 2 chế độ:
- **Text-to-Speech**: Người dùng gửi tin nhắn văn bản, Bot trả lời văn bản kèm file giọng đọc tự nhiên.
- **Voice-to-Voice Full Loop**: Người dùng nói bằng microphone $\rightarrow$ Whisper ASR $\rightarrow$ LLM Contextual Response $\rightarrow$ Edge TTS sinh file âm thanh giọng bản xứ $\rightarrow$ Trả về cho người dùng phát âm thanh tức thì.

#### A. Sơ đồ xử lý Voice-to-Voice
```mermaid
flowchart TD
    A["Học viên gửi file ghi âm giọng nói (.wav / .mp3 / .m4a)"] --> B["Lưu file tạm & Chạy preprocess_audio"]
    B --> C["Whisper ASR: Nhận diện giọng nói -> Transcribed Text"]
    C --> D["Lưu tin nhắn người dùng vào chat_messages (sender='user')"]
    D --> E["Truy vấn 6 tin nhắn hội thoại gần nhất làm Context"]
    E --> F["Tính Fluency Score (Dựa trên độ dài câu & tỉ lệ từ vựng phong phú)"]
    F --> G{"Kiểm tra Cấu hình LLM"}
    G -->|Có GEMINI_API_KEY| H["Google Gemini Flash (Temperature 0.7, max_tokens 100)"]
    G -->|Có OPENAI_API_KEY| I["OpenAI gpt-4o-mini"]
    G -->|Không có API Key| J["Smart Scenario Rule-based Fallback Response"]
    H & I & J --> K["AI Bot Reply Text"]
    K --> L["Edge-TTS: Chuyển văn bản Bot thành file MP3 với giọng nhân vật tương ứng"]
    L --> M["Lưu tin nhắn Bot vào DB (sender='bot', audio_url='/static/audio/chat/...')"]
    M --> N["Trả về ChatVoiceTurnResponse gồm cả Audio URL người dùng & Bot"]
```

#### B. Phân bổ giọng đọc Neural theo kịch bản:
- `job_interview`: `en-US-AriaNeural` (Nữ phỏng vấn viên trang trọng, chuẩn mực).
- `hotel_checkin`: `en-US-JennyNeural` (Nữ lễ tân khách sạn nhiệt tình, nhẹ nhàng).
- `restaurant_order`: `en-US-GuyNeural` (Nam phục vụ nhà hàng chuyên nghiệp).
- `daily_smalltalk`: `en-US-ChristopherNeural` (Nam bạn bè bản xứ năng động, tự nhiên).

#### C. Công thức tính điểm lưu loát (`calculate_fluency_score`):
$$\text{Unique Ratio} = \frac{|\text{Unique Words}|}{|\text{Total Words}|}$$
$$\text{Score} = \min\left(98.0, 65.0 + \min(20.0, |\text{Total Words}| \times 1.5) + (\text{Unique Ratio} \times 15.0)\right)$$

---

### 4.3. Luồng 3: Đánh giá & Chữa lỗi Bài viết (Writing Assessment & GEC)
Tệp thực thi: `app/services/writing_service.py`

Hệ thống được thiết kế với cơ chế dự phòng 3 lớp (**3-tier Fallback Engine**):
1. **Tier 1 (Google Gemini GenAI)**: Sử dụng mô hình `gemini-3.5-flash-lite` hoặc `gemini-3.6-flash` với cấu hình bắt buộc đầu ra tuân thủ chuẩn JSON Schema (`response_mime_type="application/json"`).
2. **Tier 2 (OpenAI GPT-4o-mini)**: Kích hoạt khi Gemini gặp sự cố, trả lời qua `response_format={"type": "json_object"}`.
3. **Tier 3 (Smart Heuristic Rule Engine)**: Kích hoạt khi không có kết nối internet hoặc chưa nhập API Key.
   - Kiểm tra viết hoa chữ cái "I" đơn lẻ.
   - Sửa mạo từ "a" đứng trước nguyên âm ($a \rightarrow an$).
   - Sự hòa hợp chủ ngữ - vị ngữ (Subject-Verb Agreement: *he go* $\rightarrow$ *he goes*, *they is* $\rightarrow$ *they are*).
   - Kiểm tra các lỗi chính tả phổ thông (*teh*, *recieve*, *untill*, *beautifull*, *alot*).
   - Viết hoa đầu câu và dấu chấm cuối câu.
   - Tính điểm trừ lỗi và ánh xạ sang dải điểm IELTS Writing Band ($4.0 - 8.5$).

---

### 4.4. Luồng 4: Học Từ Vựng Lặp Lại Ngắt Quãng (Flashcards SRS - Leitner Box)
Tệp thực thi: `app/services/flashcard_service.py`

Áp dụng thuật toán **Spaced Repetition System (SRS)** 5 hộp ghi nhớ (Leitner System):

| Hộp (Box Level) | Khoảng thời gian ôn tập tiếp theo | Trạng thái |
| :--- | :--- | :--- |
| **Box 1** | Sau 1 ngày (`timedelta(days=1)`) | LEARNING |
| **Box 2** | Sau 3 ngày (`timedelta(days=3)`) | LEARNING |
| **Box 3** | Sau 7 ngày (`timedelta(days=7)`) | LEARNING |
| **Box 4** | Sau 14 ngày (`timedelta(days=14)`) | LEARNING |
| **Box 5** | Sau 30 ngày (`timedelta(days=30)`) | **MASTERED (Thành thạo)** |

#### Logic chuyển dịch hộp:
```mermaid
stateDiagram-v2
    [*] --> Box1: Thẻ mới bắt đầu học
    Box1 --> Box2: Nhớ (is_remembered = True)
    Box1 --> Box1: Quên (is_remembered = False)
    
    Box2 --> Box3: Nhớ
    Box2 --> Box1: Quên (Reset về Box 1)
    
    Box3 --> Box4: Nhớ
    Box3 --> Box1: Quên (Reset về Box 1)

    Box4 --> Box5: Nhớ
    Box4 --> Box1: Quên (Reset về Box 1)

    Box5 --> Box5: Nhớ (Duy trì MASTERED - Ôn sau 30 ngày)
    Box5 --> Box1: Quên (Reset về Box 1 để học lại)
```

- **Hàm `get_cards_to_review`**: Lọc các thẻ từ có `next_review_at <= datetime.utcnow()` hoặc chưa từng được ôn tập lần nào.

---

### 4.5. Luồng 5: Đề Thi & Chấm Điểm Tự Động (Quizzes & AI Generator)
Tệp thực thi: `app/services/quiz_service.py`

1. **Sinh đề thi tự động bằng AI (`generate_quiz_with_ai`)**:
   - Nhận vào chủ đề (`topic`), số lượng câu hỏi mong muốn (`num_questions`), thời gian làm bài.
   - Prompt AI Gemini thiết kế đề thi trắc nghiệm khách quan: mỗi câu hỏi 4 phương án, đúng duy nhất 1 đáp án, kèm giải thích chi tiết bằng tiếng Việt.
   - Parse JSON và nạp trực tiếp vào CSDL MySQL trong cùng 1 transaction.
2. **Quy trình làm bài & Chấm điểm tức thì (`submit_quiz`)**:
   - Học viên nộp bài gồm danh sách câu trả lời và thời gian làm bài (`time_spent_seconds`).
   - Hệ thống tự động so khớp `selected_answer_id` với bản ghi `QuizAnswer.is_correct` (hoặc so khớp chuỗi chữ thường đối với dạng điền từ `user_input_text`).
   - Tính điểm theo công thức:
     $$\text{Score} = \frac{\text{Số câu đúng}}{\text{Tổng số câu}} \times 100$$
   - Đánh giá trạng thái `is_passed = score >= quiz.pass_score`.
   - Lưu vết toàn bộ kết quả vào `user_quiz_attempts` và chi tiết từng câu vào `user_quiz_details`.
3. **Cơ chế chống gian lận**:
   - Endpoint dành cho học viên (`GET /api/v1/quizzes/{id}`) sử dụng Schema `QuizDetailResponse` đã **ẩn toàn bộ trường `is_correct`**.
   - Chỉ endpoint quản trị (`GET /api/v1/quizzes/{id}/admin`) mới hiển thị đáp án đúng và lời giải thích.

---

### 4.6. Luồng 6: Tra Cứu Từ Điển & Tự Động Làm Giàu Bằng AI (AI Auto-Enrichment)
Tệp thực thi: `app/services/dictionary_service.py`

```mermaid
flowchart TD
    Start["User tra cứu từ khóa 'q'"] --> LocalQuery["Tìm kiếm trong MySQL dictionary_words (ilike từ hoặc nghĩa)"]
    LocalQuery --> Found{"Có kết quả trong DB không?"}
    Found -->|Có| ReturnResult["Trả về danh sách từ vựng"]
    Found -->|Không| CheckAI{"Tham số auto_ai = true?"}
    CheckAI -->|Sai| ReturnEmpty["Trả về danh sách rỗng []"]
    CheckAI -->|Đúng| CallGemini["Gọi Gemini AI phân tích từ: IPA, Part of Speech, Nghĩa TV, Ví dụ, Level CEFR"]
    CallGemini --> SaveDB["Tự động lưu từ mới vào bảng dictionary_words"]
    SaveDB --> ReturnResult
    ReturnResult --> CheckUser{"Học viên đã đăng nhập?"}
    CheckUser -->|Có| LogHistory["Ghi nhận bản ghi vào user_search_history"]
    CheckUser -->|Không| End["Hoàn tất"]
    LogHistory --> End
```

---

### 4.7. Luồng 7: Xác Thực, Phân Quyền & Báo Cáo Tiến Độ (Auth & Dashboard)
Tệp thực thi: `app/services/auth_service.py` & `app/services/progress_service.py`

1. **Xác thực bảo mật**:
   - Sử dụng **Bcrypt** để băm mật khẩu với salt ngẫu nhiên (`gensalt()`).
   - Cấp phát **JWT Bearer Token** có hạn sử dụng 1440 phút (24 giờ), payload chứa `sub` là `user_id`.
   - Endpoint đăng nhập (`/api/v1/auth/login`) hỗ trợ cả JSON payload (cho Web/Mobile frontend) và Form data (cho Swagger UI OAuth2 Authorize).
2. **Dashboard Tổng hợp (`get_user_dashboard`)**:
   - Tính trung bình điểm phát âm và cao độ giọng nói $F_0$ từ tất cả các phiên `practice_sessions`.
   - Tính điểm viết trung bình và cập nhật band điểm mới nhất từ `writing_results`.
   - Thống kê số lượng cuộc hội thoại và điểm lưu loát trung bình từ `conversations`.
   - Tập hợp 10 sự kiện học tập gần nhất theo dòng thời gian (Timeline).

---

## 5. DANH MỤC API ENDPOINTS TOÀN DIỆN (API REFERENCE)

Tất cả các API đều có tiền tố `/api/v1`:

### 5.1. Authentication & Profile (`/auth`)
| Method | Endpoint | Quyền hạn | Mô tả |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/register` | Public | Đăng ký tài khoản học viên mới, trả về JWT Token |
| `POST` | `/auth/login` | Public | Đăng nhập tài khoản (hỗ trợ cả JSON body và Form Data) |
| `POST` | `/auth/token` | Public | Đăng nhập chuẩn OAuth2 Form Data cho Swagger UI |
| `GET` | `/auth/me` | Bearer Token | Lấy thông tin chi tiết hồ sơ tài khoản hiện tại |
| `PUT` | `/auth/target-level`| Bearer Token | Cập nhật trình độ mục tiêu (`Beginner`, `Intermediate`, `Advanced`) |

### 5.2. Curriculum & Lessons (`/curriculum`)
| Method | Endpoint | Quyền hạn | Mô tả |
| :--- | :--- | :--- | :--- |
| `GET` | `/curriculum/topics` | Public | Danh sách chủ đề bài học, hỗ trợ lọc theo trình độ |
| `POST` | `/curriculum/topics` | Public / Admin | Tạo chủ đề bài học mới |
| `GET` | `/curriculum/topics/{topic_id}/lessons` | Public | Lấy danh sách bài học thuộc chủ đề (lọc SPEAKING / WRITING) |
| `POST` | `/curriculum/lessons` | Public / Admin | Tạo bài học mới trong một chủ đề |
| `GET` | `/curriculum/lessons/{lesson_id}` | Public | Chi tiết bài học kèm danh sách câu mẫu, IPA và audio |
| `POST` | `/curriculum/lessons/{lesson_id}/contents` | Public / Admin | Thêm câu mẫu luyện tập vào bài học |

### 5.3. Pronunciation AI (`/pronunciation`)
| Method | Endpoint | Quyền hạn | Mô tả |
| :--- | :--- | :--- | :--- |
| `POST` | `/pronunciation/analyze` | Optional Token | Tải file ghi âm, phân tích ngữ âm, tính điểm & nhận xét AI |
| `GET` | `/pronunciation/sessions/{session_id}` | Bearer Token | Xem lại kết quả chi tiết của một phiên luyện nói |
| `GET` | `/pronunciation/history` | Bearer Token | Danh sách lịch sử các phiên luyện nói của học viên |

### 5.4. Writing Assessment & GEC (`/writing`)
| Method | Endpoint | Quyền hạn | Mô tả |
| :--- | :--- | :--- | :--- |
| `POST` | `/writing/evaluate` | Optional Token | Chấm điểm bài viết, phát hiện lỗi ngữ pháp & dự đoán IELTS Band |
| `GET` | `/writing/history` | Bearer Token | Danh sách lịch sử các bài viết đã nộp và chấm điểm |
| `GET` | `/writing/{id}` | Bearer Token | Xem chi tiết kết quả sửa lỗi của một bài viết cụ thể |

### 5.5. Roleplay AI Chatbot (`/chat`)
| Method | Endpoint | Quyền hạn | Mô tả |
| :--- | :--- | :--- | :--- |
| `GET` | `/chat/scenarios` | Public | Lấy danh sách 4 kịch bản đóng vai giao tiếp |
| `POST` | `/chat/conversations` | Optional Token | Bắt đầu phiên trò chuyện mới (sinh kèm file audio mở đầu của Bot) |
| `GET` | `/chat/conversations` | Optional Token | Lấy danh sách các phiên hội thoại của học viên |
| `GET` | `/chat/conversations/{id}` | Optional Token | Chi tiết đoạn hội thoại và toàn bộ lịch sử tin nhắn |
| `POST` | `/chat/conversations/{id}/messages` | Optional Token | Gửi tin nhắn văn bản, nhận câu trả lời văn bản kèm âm thanh của Bot |
| `POST` | `/chat/conversations/{id}/voice` | Optional Token | Gửi file ghi âm giọng nói, nhận phản hồi Voice-to-Voice từ AI Bot |

### 5.6. Quizzes & Tests (`/quizzes`)
| Method | Endpoint | Quyền hạn | Mô tả |
| :--- | :--- | :--- | :--- |
| `GET` | `/quizzes` | Public | Lấy danh sách các đề thi kiểm tra (hỗ trợ lọc theo bài học/chủ đề) |
| `POST` | `/quizzes` | Public / Admin | Tạo bài kiểm tra thủ công kèm danh sách câu hỏi & đáp án |
| `POST` | `/quizzes/generate` | Public / Admin | Tự động tạo bài kiểm tra bằng AI Gemini theo chủ đề |
| `GET` | `/quizzes/history/my` | Optional Token | Lịch sử các lần làm bài kiểm tra của học viên |
| `GET` | `/quizzes/{quiz_id}` | Public | Lấy đề thi để làm bài (đã ẩn đáp án đúng để chống gian lận) |
| `GET` | `/quizzes/{quiz_id}/admin` | Public / Admin | Lấy đề thi đầy đủ đáp án đúng & lời giải thích chi tiết |
| `PUT` | `/quizzes/{quiz_id}` | Public / Admin | Cập nhật thông tin bài kiểm tra |
| `DELETE`| `/quizzes/{quiz_id}` | Public / Admin | Xóa bài kiểm tra và toàn bộ câu hỏi liên quan |
| `POST` | `/quizzes/{quiz_id}/questions` | Public / Admin | Thêm một câu hỏi mới vào đề thi |
| `DELETE`| `/quizzes/questions/{question_id}` | Public / Admin | Xóa một câu hỏi cụ thể |
| `POST` | `/quizzes/{quiz_id}/submit` | Optional Token | Nộp bài thi, tự động chấm điểm tức thì và lưu lịch sử |

### 5.7. Flashcards & SRS (`/flashcards`)
| Method | Endpoint | Quyền hạn | Mô tả |
| :--- | :--- | :--- | :--- |
| `GET` | `/flashcards/decks` | Optional Token | Lấy danh sách bộ thẻ công khai hoặc của học viên |
| `POST` | `/flashcards/decks` | Bearer Token | Tạo bộ thẻ Flashcard mới |
| `GET` | `/flashcards/decks/{deck_id}` | Public | Xem chi tiết bộ thẻ kèm danh sách các thẻ từ vựng |
| `POST` | `/flashcards/decks/{deck_id}/cards`| Bearer Token | Thêm thẻ từ vựng mới vào bộ thẻ |
| `GET` | `/flashcards/review` | Optional Token | Lấy danh sách các thẻ đến hạn cần ôn tập hôm nay (Spaced Repetition) |
| `POST` | `/flashcards/cards/{card_id}/review` | Optional Token | Gửi kết quả ghi nhớ (Nhớ/Quên) để thăng/hạ bậc hộp Leitner |

### 5.8. Dictionary (`/dictionary`)
| Method | Endpoint | Quyền hạn | Mô tả |
| :--- | :--- | :--- | :--- |
| `GET` | `/dictionary/search` | Optional Token | Tra cứu từ điển Anh - Việt (hỗ trợ cờ `auto_ai=true`) |
| `GET` | `/dictionary/ai-lookup` | Optional Token | Tra từ thông minh: AI tự sinh nghĩa, IPA, ví dụ và lưu DB |
| `GET` | `/dictionary/words/{word_id}` | Optional Token | Xem chi tiết thông tin một từ trong từ điển |
| `POST` | `/dictionary/words` | Bearer Token | Thêm từ mới thủ công vào từ điển |
| `GET` | `/dictionary/history` | Optional Token | Xem lịch sử tra cứu của học viên |

### 5.9. Progress & Health Check
| Method | Endpoint | Quyền hạn | Mô tả |
| :--- | :--- | :--- | :--- |
| `GET` | `/progress/dashboard` | Optional Token | Thống kê toàn diện tiến độ học tập (Speaking, Writing, Chat, Timeline) |
| `GET` | `/health/` | Public | Kiểm tra trạng thái hoạt động của server FastAPI |
| `GET` | `/health/db` | Public | Kiểm tra kết nối cơ sở dữ liệu MySQL và liệt kê các bảng |

---

## 6. HƯỚNG DẪN CẤU HÌNH & VẬN HÀNH

### 6.1. File cấu hình môi trường (`.env`)
```ini
# Cấu hình Database MySQL Aiven Cloud
DB_HOST=mysql-d043ebd-learningenglish.e.aivencloud.com
DB_PORT=11727
DB_USER=avnadmin
DB_PASSWORD=<mat_khau_database>
DB_NAME=learningenglish
DB_SSL_MODE=REQUIRED

# Cấu hình Bảo mật JWT
SECRET_KEY=super_secret_jwt_key_learning_english_2026_change_in_prod
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# Khóa API Mô hình Ngôn ngữ Lớn
GEMINI_API_KEY=<khoa_api_google_gemini>
OPENAI_API_KEY=<khoa_api_openai_neu_co>

# URL Máy chủ GPU Whisper Colab (Tùy chọn tăng tốc STT lên 0.3s)
WHISPER_COLAB_URL=
```

### 6.2. Các lệnh quản trị & kiểm thử
1. **Khởi tạo bảng trong CSDL**:
   ```bash
   python init_db.py
   ```
2. **Tạo giọng đọc mẫu cho toàn bộ bài học qua Edge-TTS**:
   ```bash
   python generate_audio_lessons.py
   ```
3. **Chạy kiểm thử toàn bộ tính năng mới (Dictionary, Flashcard, Quiz)**:
   ```bash
   python test_new_features.py
   ```
4. **Khởi chạy máy chủ Backend**:
   ```bash
   python run.py
   ```
5. **Truy cập giao diện Swagger UI tương tác trực tiếp**:
   👉 `http://127.0.0.1:8000/docs`
