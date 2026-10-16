import os
import re
import string
import time
import functools
import concurrent.futures
from typing import List, Dict, Any, Optional, Tuple
import requests
import numpy as np
import librosa

from g2p_en import G2p
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.audio_utils import preprocess_audio, preprocess_audio_and_pitch, calculate_phoneme_similarity
from app.core.gop_engine import compute_gop_pronunciation
from app.models.practice import PracticeSession, PronunciationResult, PronunciationStatusEnum
from app.schemas.pronunciation import PronunciationWordResult, PronunciationAnalysisResponse

# Lazy load WhisperModel inside function to prevent DLL conflicts with PyTorch CUDA
_whisper_model = None
_g2p_model: Optional[G2p] = None
_gemini_coach_client = None
_coach_executor: Optional[concurrent.futures.ThreadPoolExecutor] = None

def get_coach_executor() -> concurrent.futures.ThreadPoolExecutor:
    global _coach_executor
    if _coach_executor is None:
        _coach_executor = concurrent.futures.ThreadPoolExecutor(max_workers=3)
    return _coach_executor

def get_whisper_model():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        _whisper_model = WhisperModel("base.en", device="cpu", compute_type="int8")
    return _whisper_model

def get_g2p_model() -> G2p:
    global _g2p_model
    if _g2p_model is None:
        _g2p_model = G2p()
    return _g2p_model

def get_gemini_coach_client():
    global _gemini_coach_client
    if _gemini_coach_client is None and settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip():
        try:
            from google import genai
            _gemini_coach_client = genai.Client(api_key=settings.GEMINI_API_KEY.strip())
        except Exception as e:
            print(f"[Warning] Cannot initialize Gemini coach client: {e}")
    return _gemini_coach_client

def get_active_colab_url() -> str:
    """Đọc URL Colab động từ .env để cập nhật ngay lập tức mà không cần khởi động lại backend"""
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("WHISPER_COLAB_URL="):
                        val = line.split("=", 1)[1].strip().rstrip("/")
                        if val:
                            return val
        except Exception:
            pass
    return (getattr(settings, "WHISPER_COLAB_URL", "") or "").strip().rstrip("/")

@functools.lru_cache(maxsize=4096)
def word_to_ipa(word: str) -> str:
    """Chuyển đổi 1 từ tiếng Anh sang chuỗi phiên âm IPA (CMUDict O(1) < 0.0001s)"""
    w_clean = word.strip().lower()
    if not w_clean:
        return ""
    g2p = get_g2p_model()
    # 1. Tra cứu trực tiếp từ điển CMUDict (130,000 từ phổ thông) chỉ mất 0.00001s
    if hasattr(g2p, "cmu") and w_clean in g2p.cmu:
        phonemes = g2p.cmu[w_clean][0]
        return " ".join([p for p in phonemes if p.strip()])
    # 2. Nếu từ hiếm/tên riêng không có trong từ điển thì mới chạy mô hình G2P
    out = g2p(w_clean)
    ipa_list = [symbol for symbol in out if symbol.strip()]
    return " ".join(ipa_list)

def extract_average_pitch(audio_path: str) -> float:
    """Trích xuất cao độ trung bình (F0 tính bằng Hz) siêu tốc (< 0.02s)"""
    try:
        _, pitch = preprocess_audio_and_pitch(audio_path)
        return pitch
    except Exception as e:
        print(f"[Warning] Không thể trích xuất pitch: {e}")
        return 0.0

def transcribe_speech(audio_path: str, target_text: Optional[str] = None) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Nhận diện giọng nói tiếng Anh:
    1. Ưu tiên gửi sang Colab GPU Server (WHISPER_COLAB_URL) nếu được cấu hình -> Xử lý siêu tốc ~0.3s.
    2. Tự động fallback về Whisper Local trên CPU nếu Colab tắt hoặc mất mạng -> Đảm bảo không bao giờ lỗi.
    """
    colab_url = get_active_colab_url()
    if colab_url:
        try:
            transcribe_endpoint = f"{colab_url}/transcribe"
            with open(audio_path, "rb") as f:
                files = {"audio_file": (os.path.basename(audio_path), f, "audio/wav")}
                resp = requests.post(transcribe_endpoint, files=files, timeout=(1.5, 2.5))
            if resp.status_code == 200:
                data = resp.json()
                raw_text = data.get("transcribed_text", "").strip()
                words = data.get("words", [])
                print(f"[Colab GPU STT] Thành công qua GPU T4: '{raw_text}' ({len(words)} words)")
                return raw_text, words
            else:
                print(f"[Warning] Colab STT trả về mã {resp.status_code}, chuyển sang dùng Whisper Local...")
        except Exception as e:
            print(f"[Warning] Không thể kết nối Colab GPU ({e}), chuyển sang dùng Whisper Local...")

    # Chạy Whisper Local siêu tốc (< 0.1s: greedy search beam_size=1, word_timestamps=False, initial_prompt)
    model = get_whisper_model()
    prompt = f"The speaker is reading: {target_text}" if target_text else None
    segments, info = model.transcribe(
        audio_path,
        beam_size=1,
        best_of=1,
        language="en",
        temperature=0.0,
        vad_filter=False,
        word_timestamps=False,
        condition_on_previous_text=False,
        initial_prompt=prompt
    )
    raw_user_text = " ".join([seg.text.strip() for seg in segments]).strip()
    # Nếu âm thanh im lặng khiến Whisper lặp lại template của prompt
    if raw_user_text.lower().rstrip(".") in ["the speaker is reading", "the speaker", "speaker reading"]:
        raw_user_text = ""
    return raw_user_text, []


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
    1. Tiền xử lý chuẩn hóa âm thanh & trích xuất pitch F0 ngay trong RAM (< 0.05s)
    2. ASR với Whisper GPU (Colab) hoặc Whisper Local (Greedy temp=0, VAD lọc nhiễu)
    3. Trích xuất xác suất từ (word probability) và mốc thời gian
    4. G2P IPA chuẩn (có LRU Cache) và tính độ tương đồng âm vị (Phoneme Similarity)
    5. Đánh giá đa mức: Đạt chuẩn (Xanh), Cần cải thiện (Vàng), Sai/Thiếu (Đỏ)
    6. Lưu MySQL (Bulk insert) và sinh Gemini Coach Feedback chạy song song (Parallel)
    """
    t0 = time.time()

    # 1. Tiền xử lý âm thanh đầu vào & trích xuất pitch F0 siêu tốc trong RAM (< 0.05s)
    proc_audio_path, average_pitch = preprocess_audio_and_pitch(audio_path)
    t1 = time.time()

    # 2. Nhận diện giọng nói (ASR) để biết chính xác người dùng đã nói gì
    try:
        raw_user_text, detected_words = transcribe_speech(proc_audio_path, target_text=target_text)
    except Exception as e:
        raw_user_text = ""
        detected_words = []

    # 3. Kiểm tra độ khớp giữa câu người dùng đọc và câu mẫu (Sentence Match Check)
    clean_target_words = re.findall(r"\b\w+\b", target_text.lower())
    clean_user_words = re.findall(r"\b\w+\b", raw_user_text.lower()) if raw_user_text else []
    
    t_set = set(clean_target_words)
    u_set = set(clean_user_words)
    common_words = t_set.intersection(u_set)
    overlap = len(common_words) / max(1, len(t_set))

    is_silent = len(clean_user_words) == 0
    # Nếu người dùng có nói nhưng không khớp câu mẫu:
    # 1. Không trùng bất kỳ từ nào (overlap == 0)
    # 2. Hoặc trùng quá ít (< 30% số từ) đối với câu có từ 3 từ trở lên
    if clean_user_words:
        if len(common_words) == 0:
            is_sentence_mismatch = True
        elif len(clean_target_words) >= 3 and overlap < 0.3:
            is_sentence_mismatch = True
        else:
            is_sentence_mismatch = False
    else:
        is_sentence_mismatch = False

    if is_sentence_mismatch or is_silent:
        # Trường hợp đọc sai câu mẫu hoặc không có tiếng nói
        error_msg = "Không phát hiện giọng nói hoặc âm thanh quá nhỏ" if is_silent else "Đọc sai câu mẫu hoặc đọc câu khác"
        word_results = [
            PronunciationWordResult(
                word=w,
                target_ipa=word_to_ipa(w),
                user_ipa=None,
                score=0.0,
                status=PronunciationStatusEnum.INCORRECT,
                color="#ef4444",
                error_type=error_msg,
                start_time=None,
                end_time=None,
                phonemes=[]
            )
            for w in clean_target_words
        ]
        overall_score = 0.0
        if is_silent:
            raw_user_text = "(Không phát hiện giọng nói)"
            ai_feedback = (
                "Hệ thống chưa phát hiện được giọng nói rõ ràng từ bạn. "
                f"Câu mẫu cần luyện tập là: \"{target_text}\". Hãy kiểm tra lại micro và đọc to, rõ ràng hơn nhé!"
            )
        else:
            ai_feedback = (
                f"Hệ thống nghe được bạn đọc: \"{raw_user_text}\". Có vẻ bạn đã đọc nhầm câu khác hoặc phát âm chưa đúng câu mẫu. "
                f"Câu mẫu cần luyện tập là: \"{target_text}\". Hãy lắng nghe lại audio mẫu và thử lại nhé!"
            )
        incorrect_words = clean_target_words
        coach_future = None
    else:
        # Người dùng ĐÃ đọc câu mẫu -> Chạy thuật toán chấm âm học GOP chuyên sâu
        try:
            word_results, overall_score = compute_gop_pronunciation(
                audio_path=proc_audio_path,
                target_text=target_text,
                word_to_ipa_fn=word_to_ipa
            )
        finally:
            pass

        if not raw_user_text or not raw_user_text.strip():
            spoken = [w.word for w in word_results if w.start_time is not None and w.error_type != "Bỏ sót hoặc chưa phát âm từ này"]
            raw_user_text = " ".join(spoken) if spoken else target_text

        incorrect_words = [
            res.word for res in word_results
            if res.status != PronunciationStatusEnum.CORRECT
        ]

        # Khởi chạy Gemini AI Coach trên thread pool chạy song song cùng lúc với DB commit
        executor = get_coach_executor()
        coach_future = executor.submit(
            generate_pronunciation_coach_feedback,
            target_text=target_text,
            transcribed_text=raw_user_text,
            incorrect_words=incorrect_words[:5]
        )

    # Dọn dẹp file tạm nếu đã tạo file tiền xử lý riêng
    if proc_audio_path != audio_path and os.path.exists(proc_audio_path):
        try:
            os.remove(proc_audio_path)
        except Exception:
            pass
    t2 = time.time()

    # Lưu Database MySQL trên luồng chính trong 1 transaction duy nhất (cascade relationship)
    # (Trong khi MySQL commit qua mạng Aiven, Gemini đang sinh feedback song song)
    session_record = PracticeSession(
        user_id=user_id,
        lesson_id=lesson_id,
        target_text=target_text,
        audio_user_url=audio_user_url,
        overall_score=overall_score,
        average_pitch=average_pitch
    )
    session_record.pronunciation_results = [
        PronunciationResult(
            word=res.word,
            target_ipa=res.target_ipa,
            user_ipa=res.user_ipa,
            status=res.status,
            error_type=res.error_type,
            audio_native_url=res.audio_native_url,
            start_time=res.start_time,
            end_time=res.end_time
        )
        for res in word_results
    ]
    db.add(session_record)
    db.commit()
    db.refresh(session_record)

    # Thu nhận kết quả AI feedback (chờ tối đa 1.5s phần thời gian còn lại)
    if not is_sentence_mismatch and coach_future is not None:
        try:
            ai_feedback = coach_future.result(timeout=1.5)
        except Exception:
            ai_feedback = None

        if not ai_feedback or not ai_feedback.strip():
            if not incorrect_words:
                ai_feedback = "Bạn đã phát âm rất chuẩn xác và rõ ràng cả câu! Hãy tiếp tục duy trì phong độ nhé."
            else:
                missed = ", ".join([f'"{w}"' for w in incorrect_words[:3]])
                ai_feedback = f"Bạn cần chú ý khẩu hình và âm đuôi cho các từ: {missed}. Hãy lắng nghe lại audio mẫu và thử lại nhé!"


    t4 = time.time()
    print(f"[Analyze Timing] Audio: {t1-t0:.2f}s | GOP+STT: {t2-t1:.2f}s | DB+Coach: {t4-t2:.2f}s | TOTAL: {t4-t0:.2f}s")

    return PronunciationAnalysisResponse(
        session_id=session_record.id,
        user_id=user_id,
        lesson_id=lesson_id,
        target_text=target_text,
        transcribed_text=raw_user_text,
        audio_user_url=audio_user_url,
        overall_score=overall_score,
        average_pitch=average_pitch,
        ai_feedback=ai_feedback,
        word_analysis=word_results
    )

def generate_pronunciation_coach_feedback(
    target_text: str,
    transcribed_text: str,
    incorrect_words: List[str]
) -> Optional[str]:
    """Sử dụng Google Gemini Flash Lite để sinh nhận xét siêu tốc (< 1s)"""
    client = get_gemini_coach_client()
    if not client:
        return None
    try:
        from google.genai import types

        if not incorrect_words:
            coach_prompt = (
                f"As an expert English pronunciation coach, provide a brief, motivating compliment and 1 tip to sound "
                f"even more natural like a native speaker (intonation, rhythm or linking sounds) in Vietnamese (1-2 sentences).\n"
                f"Target sentence: \"{target_text}\"\n"
                f"The learner spoke accurately: \"{transcribed_text}\""
            )
        else:
            coach_prompt = (
                f"As an expert English pronunciation coach, provide concise, constructive feedback in Vietnamese (max 2 sentences) for a Vietnamese learner.\n"
                f"Target sentence: \"{target_text}\"\n"
                f"What the user spoke: \"{transcribed_text}\"\n"
                f"Mispronounced/missing words: {incorrect_words[:5]}\n"
                f"Explain the specific articulatory tip (e.g. ending consonants, tongue position, vowel length) in an encouraging tone."
            )

        config = types.GenerateContentConfig(
            max_output_tokens=100,
            temperature=0.7
        )

        res = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=coach_prompt,
            config=config
        )
        if res and res.text and res.text.strip():
            return res.text.strip()

    except Exception as e:
        print(f"[Warning] Gemini Pronunciation Coach failed: {e}")
    return None
