import sys
import os
import argparse
import string
import numpy as np
import librosa
from faster_whisper import WhisperModel
from g2p_en import G2p

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def load_models():
    print("[*] Đang nạp mô hình Whisper AI và G2P Phoneme...")
    whisper = WhisperModel("base.en", device="cpu", compute_type="int8")
    g2p = G2p()
    return whisper, g2p

def word_to_ipa(word: str, g2p: G2p) -> str:
    out = g2p(word)
    ipa_list = [symbol for symbol in out if symbol.strip()]
    return " ".join(ipa_list)

def extract_pitch(audio_path: str) -> float:
    try:
        y, sr = librosa.load(audio_path, sr=16000)
        f0, voiced_flag, voiced_probs = librosa.pyin(
            y,
            fmin=librosa.note_to_hz('C2'),
            fmax=librosa.note_to_hz('C7'),
            sr=sr,
            hop_length=512
        )
        valid_f0 = f0[~np.isnan(f0)]
        if len(valid_f0) > 0:
            return round(float(np.mean(valid_f0)), 2)
        return 0.0
    except Exception as e:
        print(f"[!] Không thể phân tích cao độ F0: {e}", flush=True)
        return 0.0

def run_demo(audio_path: str, target_text: str):
    if not os.path.exists(audio_path):
        print(f"[X] Không tìm thấy file âm thanh: {audio_path}")
        return

    print("=" * 60)
    print("      DEMO KIỂM TRA FILE GHI ÂM PHÁT ÂM TIẾNG ANH")
    print("=" * 60)
    print(f"File âm thanh : {audio_path}")
    print(f"Câu mẫu chuẩn : \"{target_text}\"")
    print("-" * 60)

    whisper, g2p = load_models()

    print("[*] Đang nhận diện giọng nói (Speech-to-Text)...")
    segments, info = whisper.transcribe(
        audio_path,
        beam_size=5,
        word_timestamps=True,
        condition_on_previous_text=False
    )
    transcribed_segments = list(segments)
    raw_user_text = " ".join([seg.text.strip() for seg in transcribed_segments])
    
    print(f"[>] Whisper nhận diện : \"{raw_user_text}\"")

    # Clean punctuation
    clean_user = raw_user_text.translate(str.maketrans('', '', string.punctuation)).lower()
    clean_target = target_text.translate(str.maketrans('', '', string.punctuation)).lower()
    user_words = clean_user.split()
    target_words = clean_target.split()

    # Phân tích từng từ
    correct_count = 0
    print("\n" + "=" * 60)
    print(f"{'TỪ MỤC TIÊU':<15} | {'IPA CHUẨN':<20} | {'TRẠNG THÁI':<15}")
    print("-" * 60)

    for i, word in enumerate(target_words):
        ipa = word_to_ipa(word, g2p)
        if (i < len(user_words) and user_words[i] == word) or (word in user_words):
            status = "\033[92m[✓ ĐÚNG]\033[0m"
            correct_count += 1
        else:
            status = "\033[91m[✗ SAI / THIẾU]\033[0m"
        print(f"{word:<15} | {ipa:<20} | {status}")

    # Tính điểm
    total_words = len(target_words)
    overall_score = round((correct_count / total_words * 100), 1) if total_words > 0 else 0.0

    print("-" * 60)
    print("[*] Đang phân tích cao độ giọng (Pitch F0)...")
    f0 = extract_pitch(audio_path)

    print("\n" + "=" * 60)
    print("               KẾT QUẢ ĐÁNH GIÁ TỔNG QUAN")
    print("=" * 60)
    print(f"-> Điểm phát âm tổng quan : {overall_score} / 100")
    print(f"-> Cao độ giọng trung bình: {f0} Hz")
    if f0 > 0:
        if f0 < 165:
            tone = "Giọng trầm / Nam"
        else:
            tone = "Giọng cao / Nữ hoặc Trẻ em"
        print(f"-> Phân loại ngữ điệu sơ bộ: {tone}")
    print("=" * 60 + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Demo kiểm tra file ghi âm phát âm")
    parser.add_argument("audio", nargs="?", default="sample.wav", help="Đường dẫn tới file .wav/.mp3")
    parser.add_argument("text", nargs="?", default="Learned English with Dora the Explained, student book one, by Sarah Dilger, publishing and copyright Oxford University Press 2019. Dora the Explain, copy by ACOM International National Inc. All Rights Reserved. CD1, listening 1. Listen, point, and said. Teachers Girl Boy Teacher girl boy", help="Câu tiếng Anh mẫu")
    args = parser.parse_args()

    run_demo(args.audio, args.text)
