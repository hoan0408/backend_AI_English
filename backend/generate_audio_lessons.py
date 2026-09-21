import os
import sys
import asyncio
import re
from app.core.database import SessionLocal
from app.models.curriculum import LessonContent
import edge_tts

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Bản đồ giọng đọc Neural cho từng nhân vật để hội thoại tự nhiên, chân thực
VOICE_MAP = {
    "anna": "en-US-JennyNeural",         # Nữ Mỹ (Trẻ trung, thân thiện)
    "sarah": "en-US-AriaNeural",         # Nữ Mỹ (Ấm áp, tự nhiên)
    "david": "en-US-GuyNeural",          # Nam Mỹ (Thanh lịch, rõ ràng)
    "tom": "en-US-ChristopherNeural",   # Nam Mỹ (Năng động)
    "barista": "en-US-AvaNeural",        # Nữ nhân viên phục vụ
    "customer": "en-US-AndrewNeural",    # Nam khách hàng
    "receptionist": "en-US-JennyNeural", # Nữ lễ tân chuyên nghiệp
    "guest": "en-US-BrianNeural",        # Nam khách lưu trú
    "interviewer": "en-US-AriaNeural",   # Nữ phỏng vấn viên chuyên nghiệp
    "candidate": "en-US-GuyNeural",      # Nam ứng viên
    "alex": "en-US-ChristopherNeural",   # Nam thảo luận công nghệ
}

DEFAULT_FEMALE_VOICE = "en-US-JennyNeural"
DEFAULT_MALE_VOICE = "en-US-GuyNeural"

def parse_speaker_and_text(target_text: str):
    """
    Tách nhân vật và câu thoại thực tế:
    Ví dụ: 'Anna: Hi there! I am Anna...' -> speaker='Anna', spoken_text='Hi there! I am Anna...'
    """
    match = re.match(r"^([A-Za-z]+)\s*:\s*(.*)$", target_text, re.DOTALL)
    if match:
        speaker = match.group(1).strip()
        spoken_text = match.group(2).strip()
        return speaker, spoken_text
    return "", target_text.strip()

def get_voice_for_speaker(speaker: str) -> str:
    key = speaker.lower()
    if key in VOICE_MAP:
        return VOICE_MAP[key]
    return DEFAULT_FEMALE_VOICE

async def generate_single_audio(content_id: int, target_text: str, audio_url: str):
    speaker, spoken_text = parse_speaker_and_text(target_text)
    voice = get_voice_for_speaker(speaker)

    # Đường dẫn file cục bộ (bỏ dấu / ở đầu nếu có)
    relative_path = audio_url.lstrip("/")
    os.makedirs(os.path.dirname(relative_path), exist_ok=True)

    speaker_tag = f"[{speaker}]" if speaker else "[Default]"
    print(f"-> ID {content_id:2d} | {speaker_tag:<15} ({voice}) -> {relative_path}")
    print(f"   Câu đọc: \"{spoken_text}\"")

    communicate = edge_tts.Communicate(spoken_text, voice)
    await communicate.save(relative_path)

async def generate_all_lesson_audios():
    print("=" * 70)
    print("   BẮT ĐẦU TẠO FILE GHI ÂM GIỌNG MẪU BẢN XỨ (EDGE NEURAL TTS)")
    print("=" * 70)

    db = SessionLocal()
    try:
        contents = (
            db.query(LessonContent)
            .filter(LessonContent.audio_url.isnot(None))
            .order_by(LessonContent.id.asc())
            .all()
        )

        total = len(contents)
        print(f"[*] Tìm thấy {total} câu thoại cần tạo file âm thanh mẫu trong Database.\n")

        if total == 0:
            print("[!] Không có bản ghi nào chứa audio_url. Hãy kiểm tra lại dữ liệu nạp!")
            return

        success_count = 0
        for item in contents:
            try:
                await generate_single_audio(item.id, item.target_text, item.audio_url)
                success_count += 1
            except Exception as e:
                print(f"[X] Lỗi khi tạo audio cho ID {item.id}: {e}")

        print("\n" + "=" * 70)
        print(f"[HOÀN TẤT] Đã tạo thành công {success_count}/{total} file âm thanh mẫu!")
        print("Tất cả file đã được lưu trong thư mục: static/audio/lessons/")
        print("=" * 70)

    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(generate_all_lesson_audios())

