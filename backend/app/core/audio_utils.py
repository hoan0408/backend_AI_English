import os
import re
import numpy as np
import librosa
import soundfile as sf
from typing import Tuple, List, Optional

# Khởi động JIT compile cho YIN trước để không làm chậm request đầu tiên
try:
    _dummy = np.zeros(2048, dtype=np.float32)
    librosa.yin(_dummy, fmin=65, fmax=400, sr=16000, hop_length=2048)
except Exception:
    pass

def load_audio_fast(file_path: str) -> Tuple[np.ndarray, int]:
    """
    Đọc file âm thanh siêu tốc hỗ trợ mọi định dạng (.wav, .mp3, .m4a, .aac, .ogg):
    1. Ưu tiên soundfile đọc trực tiếp (.wav, .ogg, .flac) -> ~0.005s
    2. Dùng ffmpeg stdout pipe chuyển thẳng về 16kHz mono (.m4a, .aac, .mp3) -> ~0.3s (nhanh gấp 12 lần librosa.load 4.2s)
    3. Fallback librosa.load nếu các phương thức trên gặp ngoại lệ
    """
    try:
        y, sr = sf.read(file_path)
        return y, sr
    except Exception:
        pass

    try:
        import subprocess, io
        cmd = ['ffmpeg', '-y', '-v', 'quiet', '-i', file_path, '-ar', '16000', '-ac', '1', '-f', 'wav', 'pipe:1']
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if proc.returncode == 0 and len(proc.stdout) > 0:
            y, sr = sf.read(io.BytesIO(proc.stdout))
            return y, sr
    except Exception:
        pass

    return librosa.load(file_path, sr=16000, mono=True)

def preprocess_audio_and_pitch(input_path: str, output_path: Optional[str] = None) -> Tuple[str, float]:
    """
    Tiền xử lý âm thanh đầu vào và tính cao độ F0 ngay trong bộ nhớ (tiết kiệm 1 lần đọc đĩa):
    1. Chuyển đổi về tần số lấy mẫu chuẩn 16,000 Hz, kênh đơn (mono)
    2. Cắt bỏ khoảng lặng thừa ở đầu và cuối (Silence trimming)
    3. Chuẩn hóa biên độ âm lượng (Peak normalization) để tránh tiếng quá nhỏ hoặc vỡ âm
    4. Trích xuất cao độ giọng nói F0 (Hz) siêu tốc trên mảng bộ nhớ (chỉ mất ~0.02s)
    """
    if output_path is None:
        base, _ = os.path.splitext(input_path)
        output_path = f"{base}_proc.wav"

    avg_pitch = 0.0
    try:
        # 1. Đọc file âm thanh siêu tốc: sf.read (.wav) hoặc ffmpeg pipe (.m4a, .mp3)
        y, sr = load_audio_fast(input_path)

        if len(y) == 0:
            return input_path, 0.0

        # Chuyển stereo sang mono nếu cần
        if hasattr(y, 'ndim') and y.ndim > 1:
            y = np.mean(y, axis=1)

        # Chuyển về 16kHz nếu khác tần số
        if sr != 16000:
            try:
                import soxr
                y = soxr.resample(y, sr, 16000)
            except Exception:
                y = librosa.resample(y, orig_sr=sr, target_sr=16000)
            sr = 16000

        # 2. Cắt khoảng lặng siêu tốc bằng Numpy Energy Threshold (< 0.005s thay vì librosa.trim 9s!)
        peak = np.max(np.abs(y)) if len(y) > 0 else 0
        if peak > 0.005:
            threshold = 0.01 * peak
            non_silent = np.where(np.abs(y) > threshold)[0]
            if len(non_silent) > 0:
                s_idx = max(0, non_silent[0] - int(sr * 0.25))  # Giữ 250ms đệm đầu tránh mất âm gió đầu
                e_idx = min(len(y), non_silent[-1] + int(sr * 0.25))  # Giữ 250ms đệm đuôi tránh mất âm đuôi
                y = y[s_idx:e_idx]

        # 3. Chuẩn hóa biên độ âm lượng
        max_val = np.max(np.abs(y)) if len(y) > 0 else 0
        if max_val > 1e-4:
            y_norm = (y / max_val) * 0.95
        else:
            y_norm = y

        # Lưu file đã xử lý cho Whisper
        sf.write(output_path, y_norm, 16000)

        # 4. Trích xuất cao độ F0 siêu tốc trên mảng numpy đã có trong RAM (chỉ lấy 6s đầu)
        y_slice = y_norm[:16000 * 6] if len(y_norm) > 16000 * 6 else y_norm
        f0 = librosa.yin(y_slice, fmin=65, fmax=400, sr=16000, hop_length=2048)
        valid_f0 = f0[~np.isnan(f0)]
        if len(valid_f0) > 0:
            human_pitch = [p for p in valid_f0 if 65.0 <= p <= 400.0]
            if human_pitch:
                avg_pitch = round(float(np.mean(human_pitch)), 2)

        return output_path, avg_pitch
    except Exception as e:
        print(f"[Warning] Audio preprocessing fallback: {e}")
        return input_path, 0.0


def preprocess_audio(input_path: str, output_path: Optional[str] = None) -> str:
    path, _ = preprocess_audio_and_pitch(input_path, output_path)
    return path


def is_audio_silent(audio_path: str, energy_thresh: float = 0.015) -> bool:
    """Kiểm tra file âm thanh có thực sự im lặng / không có tiếng nói hay không dựa vào năng lượng tín hiệu"""
    try:
        y, _ = load_audio_fast(audio_path)
        if len(y) == 0:
            return True
        peak = float(np.max(np.abs(y)))
        rms = float(np.sqrt(np.mean(y ** 2)))
        return peak < energy_thresh and rms < 0.003
    except Exception:
        return False


def levenshtein_distance(s1: List[str], s2: List[str]) -> int:
    """Tính khoảng cách Levenshtein giữa 2 danh sách âm vị hoặc ký tự"""
    m, n = len(s1), len(s2)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if s1[i - 1] == s2[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
            else:
                dp[i][j] = 1 + min(dp[i - 1][j], dp[i][j - 1], dp[i - 1][j - 1])
    return dp[m][n]

def calculate_phoneme_similarity(target_ipa: str, user_ipa: str) -> float:
    """
    Tính độ tương đồng ngữ âm (0.0 -> 1.0) giữa âm vị chuẩn và âm vị người học phát âm.
    Giúp phát hiện chính xác các lỗi sai âm nhẹ (vowel/consonant substitution) thay vì đánh giá nhị phân đúng/sai.
    """
    p1 = [p.strip() for p in target_ipa.split() if p.strip()]
    p2 = [p.strip() for p in user_ipa.split() if p.strip()]

    if not p1 and not p2:
        return 1.0
    if not p1 or not p2:
        return 0.0

    dist = levenshtein_distance(p1, p2)
    max_len = max(len(p1), len(p2))
    sim = max(0.0, 1.0 - (dist / max_len))
    return round(sim, 2)
