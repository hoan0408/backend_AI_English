import os
import re
import numpy as np
import librosa
import torch
import torchaudio
from typing import List, Tuple, Dict, Any, Optional

from app.models.practice import PronunciationStatusEnum
from app.schemas.pronunciation import PronunciationWordResult, PhonemeResult
from app.core.audio_utils import load_audio_fast

_mms_bundle = None
_mms_model = None
_mms_tokenizer = None
_mms_aligner = None
_mms_dict = None
_mms_device = None

def get_mms_pipeline():
    """Lazy load MMS Forced Alignment model on GPU if available, else CPU"""
    global _mms_bundle, _mms_model, _mms_tokenizer, _mms_aligner, _mms_dict, _mms_device
    if _mms_model is None:
        _mms_device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        _mms_bundle = torchaudio.pipelines.MMS_FA
        _mms_model = _mms_bundle.get_model().to(_mms_device)
        _mms_model.eval()
        _mms_tokenizer = _mms_bundle.get_tokenizer()
        _mms_aligner = _mms_bundle.get_aligner()
        _mms_dict = _mms_bundle.get_dict()
        print(f"[GOP Engine] MMS_FA model loaded successfully on device: {_mms_device}")
    return _mms_bundle, _mms_model, _mms_tokenizer, _mms_aligner, _mms_dict, _mms_device

def calibrate_probability_to_score(prob: float) -> float:
    """
    Quy đổi xác suất âm học (0.0 -> 1.0) từ mô hình CTC sang thang điểm 0 - 100.
    Sử dụng hàm phi tuyến power scaling để phù hợp với cảm nhận tai người:
    - prob >= 0.70 -> Score 85 - 100 (Rất tốt, đạt chuẩn bản xứ)
    - prob 0.30 - 0.69 -> Score 65 - 84 (Khá, accent nhẹ)
    - prob 0.10 - 0.29 -> Score 45 - 64 (Yếu, cần cải thiện)
    - prob < 0.10 -> Score < 45 (Bỏ sót âm / Nuốt âm / Đọc sai)
    """
    if prob <= 0.0:
        return 0.0
    val = (prob ** 0.35) * 100.0
    return round(min(100.0, max(0.0, val)), 1)

DIGRAPHS = [
    'th', 'sh', 'ch', 'wh', 'ph', 'ck', 'ng',
    'ea', 'ee', 'oo', 'ou', 'ai', 'ay', 'oa', 'ie'
]
VOWELS = set("aeiouy")
TRUE_ENDING_CONSONANTS = set("stkpdzxb")

def adjust_phonetic_char_scores(word: str, raw_scores: List[float]) -> Tuple[List[float], Optional[str]]:
    """
    Điều chỉnh điểm số ký tự theo đúng đặc thù ngữ âm tiếng Anh (English Phonetics):
    1. Xử lý các cặp chữ ghép (Digraphs: th, sh, ch, wh, ea, ee, ou, ng...) -> gán điểm chung của cả cụm
    2. Bỏ qua chữ 'e' câm ở cuối từ (leave, please, here, live, make, have...) -> không kéo tụt điểm từ
    3. Xử lý ký tự 'c' phát âm là /k/ (can, cup, cat)
    4. Xử lý đại từ nhân xưng 'i' nói lướt trong connected speech
    5. Bắt chính xác lỗi nuốt âm đuôi thực tế (/s/, /t/, /d/, /k/...)
    """
    n = len(word)
    scores = list(raw_scores)
    flagged_error = None

    if n == 0 or not scores:
        return scores, None

    # 1. Điều chỉnh cặp chữ ghép (Digraphs)
    for dg in DIGRAPHS:
        idx = 0
        while True:
            pos = word.find(dg, idx)
            if pos == -1 or pos + 1 >= n:
                break
            combined = max(scores[pos], scores[pos + 1])
            scores[pos] = combined
            scores[pos + 1] = combined
            idx = pos + 2

    # 2. Xử lý chữ 'e' câm ở cuối từ (leave, please, here, live, have, white...)
    if n >= 3 and word.endswith('e') and word[-2] not in VOWELS:
        vowel_scores = [scores[j] for j in range(n - 1) if word[j] in VOWELS]
        best_vowel = max(vowel_scores) if vowel_scores else scores[-2]
        scores[-1] = best_vowel

    # 3. Xử lý chữ 'c' đầu từ phát âm là /k/ (can, cup, cat)
    if word.startswith('c') and n >= 2:
        if scores[0] < 45.0 and scores[1] >= 55.0:
            scores[0] = max(scores[0], scores[1] * 0.85)

    # 4. Kiểm tra đại từ nhân xưng 'i' trong connected speech ("Can I have", "while I live")
    if word == 'i' and scores[0] >= 25.0:
        scores[0] = max(scores[0], 75.0)

    # 5. Kiểm tra lỗi âm đuôi thực sự (True Ending Consonants)
    # Không kiểm tra 'g' trong đuôi '-ing' vì -ing là âm mũi /ŋ/, không có âm bật /g/
    if word[-1] in TRUE_ENDING_CONSONANTS and not word.endswith('ing'):
        ending_char = word[-1]
        ending_score = scores[-1]
        if ending_score < 45.0:
            flagged_error = f"Thiếu hoặc nuốt âm đuôi '/{ending_char}/'"
    elif n >= 3 and word.endswith('e') and word[-2] in TRUE_ENDING_CONSONANTS and word[-2] in "sztd":
        ending_char = word[-2]
        ending_score = scores[-2]
        if ending_score < 45.0:
            flagged_error = f"Thiếu hoặc nuốt âm đuôi '/{ending_char}/'"

    return scores, flagged_error

def compute_gop_pronunciation(
    audio_path: str,
    target_text: str,
    word_to_ipa_fn = None
) -> Tuple[List[PronunciationWordResult], float]:
    """
    Tính điểm phát âm chuẩn âm học bằng thuật toán GOP (Goodness of Pronunciation)
    kết hợp Meta MMS Forced Alignment:
    1. Bắt chính xác thời gian và độ chuẩn của từng chữ cái / âm vị
    2. Bắt lỗi nuốt âm đuôi (/s/, /t/, /d/, /ed/, /k/, /z/, /p/...)
    3. Điều chỉnh các quy tắc âm câm và chữ ghép tiếng Anh để phản ánh đúng thực tế
    """
    raw_words = re.findall(r"[a-zA-Z']+", target_text.lower())
    if not raw_words:
        return [], 0.0

    try:
        bundle, model, tokenizer, aligner, mms_dict, device = get_mms_pipeline()

        # 2. Đọc và chuẩn hóa âm thanh về 16kHz mono tensor
        y, sr = load_audio_fast(audio_path)
        if len(y) == 0:
            return _generate_fallback_results(raw_words, word_to_ipa_fn, "Không có dữ liệu âm thanh")

        if sr != bundle.sample_rate:
            y = librosa.resample(y, orig_sr=sr, target_sr=bundle.sample_rate)

        waveform = torch.from_numpy(y).float()
        if waveform.ndim == 1:
            waveform = waveform.unsqueeze(0)
        elif waveform.ndim == 2 and waveform.shape[0] > 1:
            waveform = waveform[:1]  # mono

        waveform = waveform.to(device)

        # 3. Lọc các ký tự hợp lệ với từ điển MMS_FA
        clean_words = []
        for w in raw_words:
            filtered = "".join([c for c in w if c in mms_dict])
            clean_words.append(filtered if filtered else w)

        tokens = tokenizer(clean_words)

        # 4. Chạy mô hình Acoustic Model sinh ma trận phát xạ (Emissions)
        with torch.inference_mode():
            emission, _ = model(waveform)

        # 5. Căn chỉnh cưỡng bức (Forced Alignment)
        token_spans = aligner(emission[0], tokens)

        total_audio_duration = waveform.size(1) / bundle.sample_rate
        num_frames = emission.size(1)
        time_per_frame = total_audio_duration / max(1, num_frames)

        word_results: List[PronunciationWordResult] = []
        total_earned_score = 0.0

        for i, (orig_word, clean_word) in enumerate(zip(raw_words, clean_words)):
            target_ipa = word_to_ipa_fn(orig_word) if word_to_ipa_fn else None
            spans = token_spans[i] if i < len(token_spans) else []

            # Nếu từ không có span (hoàn toàn không tìm thấy trong audio)
            if not spans:
                word_results.append(PronunciationWordResult(
                    word=orig_word,
                    target_ipa=target_ipa,
                    user_ipa="N/A",
                    score=0.0,
                    status=PronunciationStatusEnum.INCORRECT,
                    color="#ef4444",
                    error_type="Bỏ sót hoặc chưa phát âm từ này",
                    start_time=None,
                    end_time=None,
                    phonemes=[]
                ))
                continue

            # Tính điểm thô cho từng ký tự
            raw_scores = [calibrate_probability_to_score(s.score) for s in spans]

            # Áp dụng quy tắc ngữ âm tiếng Anh (xử lý âm câm & chữ ghép digraphs)
            adj_scores, flagged_error = adjust_phonetic_char_scores(clean_word, raw_scores)

            char_results: List[PhonemeResult] = []
            for char, score in zip(clean_word, adj_scores):
                if score >= 65.0:
                    c_status = "CORRECT"
                elif score >= 40.0:
                    c_status = "WEAK"
                else:
                    c_status = "INCORRECT"

                char_results.append(PhonemeResult(
                    char=char,
                    score=score,
                    status=c_status
                ))

            # Tính điểm trung bình của từ
            word_score = round(sum(adj_scores) / max(1, len(adj_scores)), 1)
            total_earned_score += word_score

            # Kiểm tra âm vị giữa nếu có âm quá kém (< 35) mà chưa bị lỗi âm đuôi
            if not flagged_error:
                for cr in char_results:
                    if cr.status == "INCORRECT" and cr.score < 35.0:
                        flagged_error = f"Phát âm chưa chuẩn âm '{cr.char}'"
                        break

            # Xác định trạng thái và màu sắc của từ
            if word_score >= 65.0 and not flagged_error:
                status = PronunciationStatusEnum.CORRECT
                color = "#22c55e" # Xanh lá
            elif word_score >= 40.0:
                status = PronunciationStatusEnum.WEAK
                color = "#f59e0b" # Vàng
                if not flagged_error:
                    flagged_error = f"Phát âm chưa rõ ràng ({int(word_score)}%)"
            else:
                status = PronunciationStatusEnum.INCORRECT
                color = "#ef4444" # Đỏ
                if not flagged_error:
                    flagged_error = "Sai âm hoặc nuốt từ"

            start_t = round(spans[0].start * time_per_frame, 2)
            end_t = round(spans[-1].end * time_per_frame, 2)

            word_results.append(PronunciationWordResult(
                word=orig_word,
                target_ipa=target_ipa,
                user_ipa=target_ipa if status == PronunciationStatusEnum.CORRECT else None,
                score=word_score,
                status=status,
                color=color,
                error_type=flagged_error,
                start_time=start_t,
                end_time=end_t,
                phonemes=char_results
            ))

        overall_score = round(total_earned_score / max(1, len(raw_words)), 1)
        return word_results, overall_score

    except Exception as e:
        print(f"[Warning] GOP computation encountered an error: {e}")
        return _generate_fallback_results(raw_words, word_to_ipa_fn, "Lỗi phân tích âm học")

def _generate_fallback_results(raw_words, word_to_ipa_fn, error_msg: str):
    results = []
    for w in raw_words:
        target_ipa = word_to_ipa_fn(w) if word_to_ipa_fn else None
        results.append(PronunciationWordResult(
            word=w,
            target_ipa=target_ipa,
            user_ipa=None,
            score=0.0,
            status=PronunciationStatusEnum.INCORRECT,
            color="#ef4444",
            error_type=error_msg,
            start_time=None,
            end_time=None,
            phonemes=[]
        ))
    return results, 0.0
