import os
import re
import string
import time
import functools
import concurrent.futures
from typing import List, Dict, Any, Optional, Tuple
import requests
import difflib
import numpy as np
import librosa

from g2p_en import G2p
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.audio_utils import preprocess_audio, preprocess_audio_and_pitch, calculate_phoneme_similarity, is_audio_silent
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
    # Chạy Whisper Local siêu tốc (< 0.1s: greedy search beam_size=1, word_timestamps=False, initial_prompt)
    model = get_whisper_model()
    # Dùng target_text làm prompt tự nhiên để định hướng từ vựng (không dùng câu mẫu "The speaker is reading:")
    clean_prompt = re.sub(r"^[A-Za-z0-9_\s]+:\s*", "", target_text).strip() if target_text else None
    segments, info = model.transcribe(
        audio_path,
        beam_size=1,
        best_of=1,
        language="en",
        temperature=0.0,
        vad_filter=False,
        word_timestamps=False,
        condition_on_previous_text=False,
        initial_prompt=clean_prompt
    )
    raw_user_text = " ".join([seg.text.strip() for seg in segments]).strip()
    # Loại bỏ trường hợp Whisper bị lặp template hoặc tiền tố
    raw_user_text = re.sub(r"^(the speaker is reading|the speaker|speaker reading)\s*:?\s*", "", raw_user_text, flags=re.IGNORECASE).strip()
    return raw_user_text, []


def match_spoken_words(clean_target_words: List[str], clean_user_words: List[str]) -> List[int]:
    """
    Tìm vị trí các từ trong target_words mà người dùng thực tế đã phát âm (thông qua Whisper ASR).
    Sử dụng thuật toán quy hoạch động (Dynamic Programming Alignment) với bonus liên tiếp và phạt khoảng trống,
    để căn chỉnh tối ưu toàn cục (Global/Semi-Global Sequence Alignment).
    Giải quyết triệt để lỗi nhảy cóc (lookahead skip) khi câu có các từ lặp lại (ví dụ 'me', 'to', 'the')
    hoặc khi người dùng bỏ sót từ ở đầu/giữa câu.
    """
    n, m = len(clean_target_words), len(clean_user_words)
    if n == 0 or m == 0:
        return []

    target_ipas = [word_to_ipa(w) for w in clean_target_words]
    user_ipas = [word_to_ipa(w) for w in clean_user_words]

    dp = [[-1e9] * (m + 1) for _ in range(n + 1)]
    parent = [[None] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0.0

    for i in range(1, n + 1):
        dp[i][0] = dp[i - 1][0] - 0.5
        parent[i][0] = (i - 1, 0, 'del_target')
    for j in range(1, m + 1):
        dp[0][j] = dp[0][j - 1] - 0.5
        parent[0][j] = (0, j - 1, 'del_user')

    for i in range(1, n + 1):
        tw = clean_target_words[i - 1]
        tipa = target_ipas[i - 1]
        for j in range(1, m + 1):
            uw = clean_user_words[j - 1]
            uipa = user_ipas[j - 1]

            if tw == uw:
                sim = 1.0
            else:
                text_sim = difflib.SequenceMatcher(None, tw, uw).ratio()
                if text_sim >= 0.6:
                    sim = text_sim
                else:
                    phone_sim = calculate_phoneme_similarity(tipa, uipa)
                    sim = max(text_sim, phone_sim)

            # Khớp từ nếu tương đồng văn bản hoặc âm vị >= 0.55
            if sim >= 0.55:
                # Thưởng điểm nếu các từ khớp liên tiếp nhau (duy trì cụm từ tự nhiên)
                bonus = 1.0 if (i > 1 and j > 1 and parent[i - 1][j - 1] and parent[i - 1][j - 1][2] == 'match') else 0.0
                match_score = dp[i - 1][j - 1] + (3.0 * sim) + bonus
                if match_score > dp[i][j]:
                    dp[i][j] = match_score
                    parent[i][j] = (i - 1, j - 1, 'match')

            # Tùy chọn bỏ qua từ trong target (người dùng bỏ sót từ)
            skip_target = dp[i - 1][j] - 0.5
            if skip_target > dp[i][j]:
                dp[i][j] = skip_target
                parent[i][j] = (i - 1, j, 'del_target')

            # Tùy chọn bỏ qua từ thừa của người dùng (từ đệm như um, uh)
            skip_user = dp[i][j - 1] - 0.5
            if skip_user > dp[i][j]:
                dp[i][j] = skip_user
                parent[i][j] = (i, j - 1, 'del_user')

    # Truy vết kết quả
    curr_i, curr_j = n, m
    matched_target_indices = []
    while curr_i > 0 or curr_j > 0:
        p = parent[curr_i][curr_j]
        if not p:
            break
        pi, pj, action = p
        if action == 'match':
            matched_target_indices.append(curr_i - 1)
        curr_i, curr_j = pi, pj

    matched_target_indices.reverse()
    return matched_target_indices


def save_practice_session_async(
    user_id: int,
    lesson_id: Optional[int],
    target_text: str,
    audio_user_url: Optional[str],
    overall_score: float,
    average_pitch: float,
    word_results: List[PronunciationWordResult]
):
    """Lưu phiên luyện tập vào MySQL trong background thread để không chặn HTTP response của người dùng"""
    from app.core.database import SessionLocal
    db = SessionLocal()
    try:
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
    except Exception as e:
        print(f"[Warning] Background DB save error: {e}")
        db.rollback()
    finally:
        db.close()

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
    2. Chạy Whisper ASR để nhận diện chính xác các từ người dùng thực tế đã phát âm
    3. Đối soát câu mẫu với Selective Forced Alignment:
       - Nếu đọc sai/lạc đề hoàn toàn: đánh dấu đọc sai câu mẫu, score = 0.0
       - Nếu đọc thiếu từ (bỏ sót): chỉ chạy Forced Aligner (MMS_FA) trên các từ thực tế đã phát âm,
         các từ bị bỏ sót được gán điểm 0.0 rõ ràng mà không làm méo mó các từ đã đọc hoặc sinh lỗi âm vị giả
       - Nếu đọc đầy đủ câu: chạy Forced Aligner trên toàn bộ câu
    4. G2P IPA chuẩn và tính điểm âm vị GOP
    5. Phản hồi sư phạm tức thì và lưu MySQL trong Background Thread
    """
    t0 = time.time()

    # Chuẩn hóa target_text (loại bỏ tiền tố nhân vật như "Anna: ", "David: ")
    clean_target_text = re.sub(r"^[A-Za-z0-9_\s]+:\s*", "", target_text).strip()
    if not clean_target_text:
        clean_target_text = target_text

    raw_target_words = re.findall(r"[a-zA-Z']+", clean_target_text)
    clean_target_words = [w.lower() for w in raw_target_words]
    executor = get_coach_executor()

    # 1. Tiền xử lý âm thanh đầu vào & trích xuất pitch F0 siêu tốc trong RAM (< 0.05s)
    proc_audio_path, average_pitch = preprocess_audio_and_pitch(audio_path)
    t1 = time.time()

    # Kiểm tra năng lượng tín hiệu thực tế để phát hiện im lặng chính xác
    audio_silent = is_audio_silent(proc_audio_path)

    if audio_silent:
        raw_user_text = "(Không phát hiện giọng nói)"
        word_results = [
            PronunciationWordResult(
                word=w,
                target_ipa=word_to_ipa(w),
                user_ipa=None,
                score=0.0,
                status=PronunciationStatusEnum.INCORRECT,
                color="#ef4444",
                error_type="Không phát hiện giọng nói hoặc âm thanh quá nhỏ",
                start_time=None,
                end_time=None,
                phonemes=[]
            )
            for w in raw_target_words
        ]
        overall_score = 0.0
        ai_feedback = (
            "Hệ thống chưa phát hiện được giọng nói rõ ràng từ bạn. "
            f"Câu mẫu cần luyện tập là: \"{clean_target_text}\". Hãy kiểm tra lại micro và đọc to, rõ ràng hơn nhé!"
        )
    else:
        # 2. Nhận diện giọng nói thực tế từ âm thanh thu âm bằng Whisper
        try:
            raw_user_text, detected_words = transcribe_speech(proc_audio_path, clean_target_text)
        except Exception as e:
            print(f"[Warning] transcribe_speech failed: {e}")
            raw_user_text, detected_words = "", []

        clean_user_words = [w.lower() for w in re.findall(r"[a-zA-Z']+", raw_user_text)] if raw_user_text else []
        matched_indices = match_spoken_words(clean_target_words, clean_user_words)

        # 3. Kiểm tra độ khớp câu mẫu:
        # Coi là đọc lạc đề hoàn toàn nếu nói >= 3 từ nhưng không khớp từ nào với câu mẫu và không có từ nào tương đồng âm vị
        is_sentence_mismatch = False
        if len(clean_user_words) >= 3 and len(clean_target_words) >= 3 and len(matched_indices) == 0:
            has_similar = any(
                calculate_phoneme_similarity(word_to_ipa(uw), word_to_ipa(tw)) >= 0.5
                for uw in clean_user_words[:5]
                for tw in clean_target_words[:5]
            )
            if not has_similar:
                is_sentence_mismatch = True

        if is_sentence_mismatch:
            word_results = [
                PronunciationWordResult(
                    word=w,
                    target_ipa=word_to_ipa(w),
                    user_ipa=None,
                    score=0.0,
                    status=PronunciationStatusEnum.INCORRECT,
                    color="#ef4444",
                    error_type="Đọc sai câu mẫu hoặc đọc câu khác",
                    start_time=None,
                    end_time=None,
                    phonemes=[]
                )
                for w in raw_target_words
            ]
            overall_score = 0.0
            ai_feedback = (
                f"Hệ thống nghe được bạn đọc: \"{raw_user_text}\". Có vẻ bạn đã đọc nhầm câu khác hoặc phát âm chưa đúng câu mẫu. "
                f"Câu mẫu cần luyện tập là: \"{clean_target_text}\". Hãy lắng nghe lại audio mẫu và thử lại nhé!"
            )
        elif 0 < len(matched_indices) < len(clean_target_words):
            # Người dùng chỉ đọc một phần câu (bỏ sót từ):
            # Chỉ gửi các từ thực tế đã phát âm vào Forced Aligner (MMS_FA) để căn chỉnh chính xác,
            # tránh việc MMS_FA ép các từ chưa nói vào vùng im lặng/nhiễu nền gây sinh điểm và lỗi âm vị ảo.
            spoken_target_words = [raw_target_words[i] for i in matched_indices]
            spoken_target_text = " ".join(spoken_target_words)
            try:
                res_spoken, _ = compute_gop_pronunciation(proc_audio_path, spoken_target_text, word_to_ipa)
            except Exception as e:
                print(f"[Warning] GOP computation error for partial speech: {e}")
                res_spoken = []

            spoken_map = {idx: res for idx, res in zip(matched_indices, res_spoken)}
            word_results = []
            total_score = 0.0
            missing_words = []

            for i, orig_w in enumerate(raw_target_words):
                if i in spoken_map:
                    word_results.append(spoken_map[i])
                    total_score += (spoken_map[i].score or 0.0)
                else:
                    missing_words.append(orig_w)
                    word_results.append(PronunciationWordResult(
                        word=orig_w,
                        target_ipa=word_to_ipa(orig_w),
                        user_ipa=None,
                        score=0.0,
                        status=PronunciationStatusEnum.INCORRECT,
                        color="#ef4444",
                        error_type="Bỏ sót hoặc chưa phát âm từ này",
                        start_time=None,
                        end_time=None,
                        phonemes=[]
                    ))

            overall_score = round(total_score / max(1, len(raw_target_words)), 1)

            # AI feedback sư phạm thông minh cho trường hợp đọc thiếu từ
            weak_or_incorrect = [
                spoken_map[i].word for i in matched_indices
                if i in spoken_map and spoken_map[i].status != PronunciationStatusEnum.CORRECT
            ]
            missed_str = ", ".join([f'"{w}"' for w in missing_words[:4]])
            if len(missing_words) > 4:
                missed_str += ", ..."

            if weak_or_incorrect:
                weak_str = ", ".join([f'"{w}"' for w in weak_or_incorrect[:3]])
                ai_feedback = (
                    f"Bạn đã đọc một phần câu. Cần chú ý thêm phát âm từ: {weak_str}, "
                    f"và câu còn thiếu các từ: {missed_str}. Hãy luyện tập đọc trọn vẹn cả câu nhé!"
                )
            else:
                ai_feedback = (
                    f"Bạn đã phát âm rất tốt các từ đã đọc! Tuy nhiên câu còn thiếu các từ: {missed_str}. "
                    "Hãy lắng nghe lại audio mẫu và luyện tập đọc trọn vẹn cả câu nhé!"
                )
        else:
            # Người dùng đọc đầy đủ câu (hoặc fallback khi Whisper không bắt được từ cụ thể)
            try:
                word_results, overall_score = compute_gop_pronunciation(proc_audio_path, clean_target_text, word_to_ipa)
            except Exception as e:
                print(f"[Warning] GOP computation error: {e}")
                word_results, overall_score = [], 0.0

            if not raw_user_text or not raw_user_text.strip():
                spoken = [w.word for w in word_results if w.start_time is not None]
                raw_user_text = " ".join(spoken) if spoken else clean_target_text

            incorrect_words = [
                res.word for res in word_results
                if res.status != PronunciationStatusEnum.CORRECT
            ]

            # 4. Phản hồi sư phạm âm học tức thì (< 0.001s, không tốn thời gian chờ Gemini):
            if not incorrect_words:
                ai_feedback = "Bạn đã phát âm rất chuẩn xác và rõ ràng cả câu! Hãy tiếp tục duy trì phong độ nhé."
            else:
                missed = ", ".join([f'"{w}"' for w in incorrect_words[:3]])
                ai_feedback = f"Bạn cần chú ý khẩu hình và âm đuôi cho các từ: {missed}. Hãy lắng nghe lại audio mẫu và thử lại nhé!"

    # Dọn dẹp file tạm nếu đã tạo file tiền xử lý riêng
    if proc_audio_path != audio_path and os.path.exists(proc_audio_path):
        try:
            os.remove(proc_audio_path)
        except Exception:
            pass
    t2 = time.time()

    # 5. Lưu phiên luyện tập trực tiếp vào Database MySQL để lấy real ID và đảm bảo tính toàn vẹn cho Streak & Lịch sử
    real_session_id = 0
    if user_id:
        try:
            session_record = PracticeSession(
                user_id=user_id,
                lesson_id=lesson_id,
                target_text=clean_target_text,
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
            real_session_id = session_record.id
        except Exception as e:
            print(f"[Error] Failed to save practice session directly: {e}")
            db.rollback()
            real_session_id = 0

    t4 = time.time()
    print(f"[Analyze Timing] Audio: {t1-t0:.2f}s | Parallel AI: {t2-t1:.2f}s | DB Save: {t4-t2:.2f}s | Total: {t4-t0:.2f}s (ID: {real_session_id})")

    return PronunciationAnalysisResponse(
        session_id=real_session_id,
        user_id=user_id,
        lesson_id=lesson_id,
        target_text=clean_target_text,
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
