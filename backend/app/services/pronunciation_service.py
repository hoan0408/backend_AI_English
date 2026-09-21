import string
from typing import List, Dict, Any, Optional
import numpy as np
import librosa
from faster_whisper import WhisperModel
from g2p_en import G2p
from sqlalchemy.orm import Session
from app.models.practice import PracticeSession, PronunciationResult, PronunciationStatusEnum
from app.schemas.pronunciation import PronunciationWordResult, PronunciationAnalysisResponse

# Lazy load models để tiết kiệm tài nguyên khi khởi động
_whisper_model: Optional[WhisperModel] = None
_g2p_model: Optional[G2p] = None

def get_whisper_model() -> WhisperModel:
    global _whisper_model
    if _whisper_model is None:
        _whisper_model = WhisperModel("base.en", device="cpu", compute_type="int8")
    return _whisper_model

def get_g2p_model() -> G2p:
    global _g2p_model
    if _g2p_model is None:
        _g2p_model = G2p()
    return _g2p_model

def word_to_ipa(word: str) -> str:
    """Chuyển đổi 1 từ tiếng Anh sang chuỗi phiên âm IPA"""
    g2p = get_g2p_model()
    out = g2p(word)
    ipa_list = [symbol for symbol in out if symbol.strip()]
    return " ".join(ipa_list)

def extract_average_pitch(audio_path: str) -> float:
    """Trích xuất cao độ trung bình (F0 tính bằng Hz) từ file âm thanh sử dụng librosa"""
    try:
        y, sr = librosa.load(audio_path, sr=16000)
        # Sử dụng thuật toán pYIN để ước lượng tần số cơ bản F0
        f0, voiced_flag, voiced_probs = librosa.pyin(
            y,
            fmin=librosa.note_to_hz('C2'),  # ~65 Hz
            fmax=librosa.note_to_hz('C7'),  # ~2093 Hz
            sr=sr,
            hop_length=512
        )
        valid_f0 = f0[~np.isnan(f0)]
        if len(valid_f0) > 0:
            return round(float(np.mean(valid_f0)), 2)
        return 0.0
    except Exception as e:
        print(f"[Warning] Không thể trích xuất pitch: {e}")
        return 0.0

def analyze_and_save_pronunciation(
    db: Session,
    user_id: int,
    audio_path: str,
    target_text: str,
    lesson_id: Optional[int] = None,
    audio_user_url: Optional[str] = None
) -> PronunciationAnalysisResponse:
    """
    Tiến hành phân tích toàn diện phát âm:
    1. ASR với Whisper để lấy văn bản và thời gian từng từ
    2. G2P IPA chuẩn cho từng từ mục tiêu
    3. So sánh đối chiếu word-level (Xanh / Đỏ)
    4. Phân tích cao độ trung bình F0 với Librosa
    5. Lưu kết quả vào practice_sessions và pronunciation_results trong MySQL
    """
    model = get_whisper_model()
    
    # 1. Nhận diện giọng nói với Whisper
    segments, info = model.transcribe(
        audio_path,
        beam_size=5,
        word_timestamps=True,
        condition_on_previous_text=False
    )
    
    transcribed_segments = list(segments)
    raw_user_text = " ".join([seg.text.strip() for seg in transcribed_segments])
    
    # Làm sạch dấu câu để so sánh chính xác
    clean_user_text = raw_user_text.translate(str.maketrans('', '', string.punctuation)).lower()
    clean_target_text = target_text.translate(str.maketrans('', '', string.punctuation)).lower()
    
    user_words = clean_user_text.split()
    target_words = clean_target_text.split()
    
    # Trích xuất timestamps các từ từ Whisper nếu có
    detected_word_timings: Dict[str, Dict[str, float]] = {}
    for seg in transcribed_segments:
        if seg.words:
            for w in seg.words:
                cleaned_w = w.word.strip().translate(str.maketrans('', '', string.punctuation)).lower()
                if cleaned_w and cleaned_w not in detected_word_timings:
                    detected_word_timings[cleaned_w] = {
                        "start": round(w.start, 2),
                        "end": round(w.end, 2)
                    }
    
    # 2. Phân tích đối chiếu từng từ
    word_results: List[PronunciationWordResult] = []
    correct_count = 0
    
    for i, word in enumerate(target_words):
        target_ipa = word_to_ipa(word)
        timing = detected_word_timings.get(word, {})
        start_time = timing.get("start")
        end_time = timing.get("end")
        
        # Bắt chính xác theo vị trí hoặc sự xuất hiện
        if i < len(user_words) and user_words[i] == word:
            status = PronunciationStatusEnum.CORRECT
            color = "#22c55e" # Xanh lá
            error_type = None
            correct_count += 1
            user_ipa = target_ipa
        elif word in user_words:
            status = PronunciationStatusEnum.CORRECT
            color = "#22c55e"
            error_type = None
            correct_count += 1
            user_ipa = target_ipa
        else:
            status = PronunciationStatusEnum.INCORRECT
            color = "#ef4444" # Đỏ
            error_type = "Sai âm hoặc thiếu từ"
            user_ipa = word_to_ipa(user_words[i]) if i < len(user_words) else "N/A"
            
        word_results.append(PronunciationWordResult(
            word=word,
            target_ipa=target_ipa,
            user_ipa=user_ipa,
            status=status,
            color=color,
            error_type=error_type,
            start_time=start_time,
            end_time=end_time
        ))
        
    # 3. Tính điểm tổng quan (Overall Score: 0 -> 100)
    total_target_words = len(target_words)
    overall_score = round((correct_count / total_target_words * 100), 1) if total_target_words > 0 else 0.0
    
    # 4. Đo cao độ trung bình (F0) bằng Librosa
    average_pitch = extract_average_pitch(audio_path)
    
    # 5. Lưu phiên thực hành vào Database MySQL
    session_record = PracticeSession(
        user_id=user_id,
        lesson_id=lesson_id,
        target_text=target_text,
        audio_user_url=audio_user_url,
        overall_score=overall_score,
        average_pitch=average_pitch
    )
    db.add(session_record)
    db.commit()
    db.refresh(session_record)
    
    # Lưu chi tiết từng từ vào pronunciation_results
    for res in word_results:
        result_record = PronunciationResult(
            session_id=session_record.id,
            word=res.word,
            target_ipa=res.target_ipa,
            user_ipa=res.user_ipa,
            status=res.status,
            error_type=res.error_type,
            audio_native_url=res.audio_native_url,
            start_time=res.start_time,
            end_time=res.end_time
        )
        db.add(result_record)
        
    db.commit()
    
    return PronunciationAnalysisResponse(
        session_id=session_record.id,
        user_id=user_id,
        lesson_id=lesson_id,
        target_text=target_text,
        transcribed_text=raw_user_text,
        overall_score=overall_score,
        average_pitch=average_pitch,
        word_analysis=word_results
    )

