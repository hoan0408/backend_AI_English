import os
import re
import numpy as np
import librosa
import soundfile as sf
from typing import Tuple, List, Optional

def preprocess_audio(input_path: str, output_path: Optional[str] = None) -> str:
    """
    Tiền xử lý âm thanh đầu vào để tối ưu hóa độ chính xác nhận diện:
    1. Chuyển đổi về tần số lấy mẫu chuẩn 16,000 Hz, kênh đơn (mono)
    2. Cắt bỏ khoảng lặng thừa ở đầu và cuối (Silence trimming)
    3. Chuẩn hóa biên độ âm lượng (Peak normalization) để tránh tiếng quá nhỏ hoặc vỡ âm
    """
    if output_path is None:
        base, _ = os.path.splitext(input_path)
        output_path = f"{base}_proc.wav"

    try:
        y, sr = librosa.load(input_path, sr=16000, mono=True)
        if len(y) == 0:
            return input_path

        # Cắt khoảng lặng đầu và cuối (>25dB)
        y_trimmed, _ = librosa.effects.trim(y, top_db=25)
        if len(y_trimmed) == 0:
            y_trimmed = y

        # Chuẩn hóa biên độ âm lượng về mức an toàn 0.95
        max_val = np.max(np.abs(y_trimmed))
        if max_val > 1e-4:
            y_norm = (y_trimmed / max_val) * 0.95
        else:
            y_norm = y_trimmed

        sf.write(output_path, y_norm, 16000)
        return output_path
    except Exception as e:
        print(f"[Warning] Audio preprocessing fallback to raw audio: {e}")
        return input_path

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
