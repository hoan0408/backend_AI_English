import sys
import torch
from faster_whisper import WhisperModel
from g2p_en import G2p
import librosa
import numpy as np
import string

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# -------------------------------------------------------------
# 1. INITIALIZE MODELS
# -------------------------------------------------------------
print("Loading models...")
whisper_model = WhisperModel("base.en", device="cpu", compute_type="int8")
g2p = G2p()

def text_to_ipa(text):
    """ Chuyển văn bản Tiếng Anh sang chuỗi IPA """
    out = g2p(text)
    ipa_list = [symbol for symbol in out if symbol.strip() and symbol.isalpha()]
    return ipa_list

def analyze_pronunciation(audio_path, target_text):
    print(f"\n[1] Processing audio: {audio_path}")
    
    # --- STEP 1: ASR WITH WHISPER ---
    segments, info = whisper_model.transcribe(
        audio_path, 
        beam_size=5,
        condition_on_previous_text=False,
        repetition_penalty=1.2
    )
    raw_user_text = " ".join([segment.text.strip() for segment in segments])
    
    # Làm sạch dấu câu (loại bỏ dấu chấm, phẩy...) để so sánh chuẩn xác
    clean_user_text = raw_user_text.translate(str.maketrans('', '', string.punctuation)).lower()
    clean_target_text = target_text.translate(str.maketrans('', '', string.punctuation)).lower()
    
    print(f"-> Target Text : '{target_text}'")
    print(f"-> Whisper Text: '{raw_user_text}'")
    
    # --- STEP 2: CONVERT TO IPA ---
    target_ipa = text_to_ipa(clean_target_text)
    user_ipa = text_to_ipa(clean_user_text)
    
    print(f"-> Target IPA : {' '.join(target_ipa)}")
    print(f"-> User IPA   : {' '.join(user_ipa)}")
    
    # --- STEP 3: COMPARE & HIGHLIGHT ---
    target_words = clean_target_text.split()
    user_words = clean_user_text.split()
    
    analysis_results = []
    
    for i, word in enumerate(target_words):
        word_ipa = text_to_ipa(word)
        word_ipa_str = " ".join(word_ipa) if word_ipa else "N/A"
        
        # Bắt chính xác từ theo vị trí hoặc sự xuất hiện trong chuỗi đã làm sạch
        if i < len(user_words) and user_words[i] == word:
            status = "CORRECT"
            color_code = "\033[92m" # Green
            reason = "Phát âm chuẩn"
        elif word in user_words:
            status = "CORRECT"
            color_code = "\033[92m"
            reason = "Phát âm chuẩn"
        else:
            status = "INCORRECT / MISSING"
            color_code = "\033[91m" # Red
            reason = "Phát âm sai hoặc thiếu âm"
            
        analysis_results.append({
            "word": word,
            "target_ipa": word_ipa_str,
            "status": status,
            "color_code": color_code,
            "reason": reason
        })

    # --- STEP 4: PRINT RESULT ---
    print("\n[2] DIAGNOSTIC RESULT:")
    print("-----------------------------------------")
    for res in analysis_results:
        print(f"{res['color_code']}{res['word']} [{res['target_ipa']}] -> {res['status']} ({res['reason']})\033[0m")
    print("-----------------------------------------")

if __name__ == "__main__":
    TEST_AUDIO_FILE = "sample.wav" 
    TARGET_TEXT = "I want to buy a dog"
    
    try:
        analyze_pronunciation(TEST_AUDIO_FILE, TARGET_TEXT)
    except FileNotFoundError:
        print(f"\n[X] Chưa thấy file '{TEST_AUDIO_FILE}'. Hãy kiểm tra lại tên file!")