from faster_whisper import WhisperModel
import time

# 1. Khởi tạo mô hình
print("Đang tải mô hình Whisper...")
model = WhisperModel("base.en", device="cpu", compute_type="int8")

# 2. Cấu hình file âm thanh cần test
AUDIO_FILE = "sample.wav"

print(f"\n[+] Đang xử lý và nghe file: '{AUDIO_FILE}'...")
start_time = time.time()

# 3. Tiến hành nhận diện giọng nói
segments, info = model.transcribe(
    AUDIO_FILE,
    beam_size=5,
    condition_on_previous_text=False, # Chống lặp câu
    word_timestamps=True              # Trích xuất thời gian từng từ
)

print(f"-> Ngôn ngữ phát hiện: {info.language} (Độ tin cậy: {info.language_probability:.2f})")
print(f"-> Thời lượng file: {info.duration:.2f} giây")
print("\n--- NỘI DUNG WHISPER NGHE ĐƯỢC ---")

full_text = []
for segment in segments:
    print(f"[{segment.start:.2f}s -> {segment.end:.2f}s]: {segment.text}")
    full_text.append(segment.text)

execution_time = time.time() - start_time
print("-----------------------------------")
print(f"Văn bản gộp hoàn chỉnh: 'xxxxxxxxxxxxxxxx'".replace("xxxxxxxxxxxxxxxx", " ".join(full_text).strip()))
print(f"Thời gian AI xử lý: {execution_time:.2f} giây")