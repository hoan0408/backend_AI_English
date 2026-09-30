import os
import uuid
import asyncio
import random
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
import edge_tts
from app.core.config import settings
from app.core.audio_utils import preprocess_audio
from app.models.chat import Conversation, ChatMessage, ChatSenderEnum
from app.schemas.chat import (
    ScenarioItem,
    ChatMessageResponse,
    ConversationDetailResponse,
    ChatVoiceTurnResponse
)

SCENARIO_VOICES: Dict[str, str] = {
    "job_interview": "en-US-AriaNeural",       # Nữ phỏng vấn viên chuyên nghiệp
    "hotel_checkin": "en-US-JennyNeural",      # Nữ lễ tân khách sạn
    "restaurant_order": "en-US-GuyNeural",     # Nam bồi bàn
    "daily_smalltalk": "en-US-ChristopherNeural" # Nam bạn thân bản xứ
}

SCENARIOS: Dict[str, ScenarioItem] = {
    "job_interview": ScenarioItem(
        id="job_interview",
        title="Job Interview (Phỏng vấn xin việc)",
        description="Đóng vai ứng viên trả lời các câu hỏi phỏng vấn tiếng Anh từ nhà tuyển dụng.",
        bot_role="Interviewer (Nhà tuyển dụng chuyên nghiệp)",
        user_role="Candidate (Ứng viên)",
        starter_message="Hello and welcome! Thank you for taking the time to speak with me today. Could you please introduce yourself and tell me a bit about your background?"
    ),
    "hotel_checkin": ScenarioItem(
        id="hotel_checkin",
        title="Hotel Check-in & Inquiries (Khách sạn & Đặt phòng)",
        description="Thực hành giao tiếp với lễ tân khách sạn để nhận phòng và hỏi các tiện ích.",
        bot_role="Hotel Receptionist (Lễ tân khách sạn)",
        user_role="Guest (Khách lưu trú)",
        starter_message="Good afternoon, welcome to Grand Palace Hotel! How may I assist you with your reservation today?"
    ),
    "restaurant_order": ScenarioItem(
        id="restaurant_order",
        title="Ordering at a Restaurant (Gọi món tại nhà hàng)",
        description="Luyện tập đặt bàn, chọn món ăn và đồ uống tại một nhà hàng Âu.",
        bot_role="Waiter (Bồi bàn thân thiện)",
        user_role="Customer (Khách hàng)",
        starter_message="Good evening! Welcome to Bistro Paris. Would you like to start with something to drink or see our dinner specials?"
    ),
    "daily_smalltalk": ScenarioItem(
        id="daily_smalltalk",
        title="Casual Small Talk with a Friend (Hội thoại bạn bè thường ngày)",
        description="Trò chuyện thân mật về sở thích, thời tiết và kế hoạch cuối tuần.",
        bot_role="Native English Friend (Bạn người bản xứ)",
        user_role="Learner (Người học)",
        starter_message="Hey there! How has your week been going so far? Anything exciting planned for the weekend?"
    )
}

def get_all_scenarios() -> List[ScenarioItem]:
    return list(SCENARIOS.values())

def get_scenario_by_id(scenario_id: str) -> Optional[ScenarioItem]:
    return SCENARIOS.get(scenario_id)

def calculate_fluency_score(user_text: str, history_len: int) -> float:
    """Tính toán điểm lưu loát (Fluency Score: 0 -> 100) dựa trên độ dài, từ vựng và số lượt nói"""
    words = user_text.split()
    word_count = len(words)
    if word_count == 0:
        return 50.0
    
    # Đánh giá độ phong phú từ vựng (unique words)
    unique_ratio = len(set(w.lower() for w in words)) / word_count
    
    # Điểm cơ sở
    base = 65.0
    length_bonus = min(20.0, word_count * 1.5)
    vocab_bonus = unique_ratio * 15.0
    
    score = round(min(98.0, base + length_bonus + vocab_bonus), 1)
    return score

_gemini_client = None

def get_gemini_client():
    """Tái sử dụng singleton client để giữ kết nối HTTP Keep-Alive, giảm độ trễ mạng"""
    global _gemini_client
    if _gemini_client is None and settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip():
        from google import genai
        _gemini_client = genai.Client(api_key=settings.GEMINI_API_KEY.strip())
    return _gemini_client

def generate_bot_reply(scenario: ScenarioItem, conversation_history: List[ChatMessage], latest_user_msg: str) -> str:
    """Sinh phản hồi từ AI Bot siêu tốc qua Gemini Flash Lite (dưới 1 giây)"""
    # 1. Sử dụng Google Gemini nếu có GEMINI_API_KEY
    client = get_gemini_client()
    if client:
        try:
            from google.genai import types
            
            system_instruction = (
                f"You are roleplaying as {scenario.bot_role} in an English learning session titled '{scenario.title}'. "
                f"The user is playing the role of {scenario.user_role}. "
                f"Respond naturally, concisely (1-2 sentences only), encouraging the learner to practice speaking English. "
                f"Keep the dialogue engaging, friendly, and appropriate to the scenario."
            )
            
            dialogue_lines = []
            for msg in conversation_history[-6:]:
                sender_str = msg.sender.value if hasattr(msg.sender, "value") else str(msg.sender)
                sender_name = "Bot" if sender_str.lower() == "bot" else "User"
                dialogue_lines.append(f"{sender_name}: {msg.message_text}")
            dialogue_lines.append(f"User: {latest_user_msg}")
            
            full_prompt = f"{system_instruction}\n\nRecent Conversation:\n" + "\n".join(dialogue_lines) + f"\n\n{scenario.bot_role}:"
            
            config = types.GenerateContentConfig(
                max_output_tokens=100,
                temperature=0.7
            )
            
            for model_name in ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"]:
                try:
                    response = client.models.generate_content(
                        model=model_name,
                        contents=full_prompt,
                        config=config
                    )
                    if response and response.text and response.text.strip():
                        return response.text.strip()
                except Exception as m_err:
                    continue
        except Exception as e:
            print(f"[Warning] Chatbot Gemini API failed: {e}")


    # 2. Sử dụng OpenAI nếu có OPENAI_API_KEY
    if settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip():
        try:
            from openai import OpenAI
            client = OpenAI(api_key=settings.OPENAI_API_KEY)
            
            messages_payload = [
                {
                    "role": "system",
                    "content": f"You are roleplaying as {scenario.bot_role} in a conversation titled '{scenario.title}'. "
                               f"The user is playing the role of {scenario.user_role}. "
                               f"Respond naturally, concisely (1-3 sentences), encouraging the learner to speak more English. "
                               f"Keep the dialogue engaging and context-appropriate."
                }
            ]
            for msg in conversation_history[-6:]:
                sender_str = msg.sender.value if hasattr(msg.sender, "value") else str(msg.sender)
                role = "assistant" if sender_str.lower() == "bot" else "user"
                messages_payload.append({"role": role, "content": msg.message_text})
                
            messages_payload.append({"role": "user", "content": latest_user_msg})
            
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages_payload,
                max_tokens=150,
                temperature=0.7
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"[Warning] Chatbot OpenAI failed, using fallback: {e}")

    # Fallback responses theo kịch bản thông minh
    user_lower = latest_user_msg.lower()
    if scenario.id == "job_interview":
        if "experience" in user_lower or "worked" in user_lower or "years" in user_lower:
            return "That's impressive experience! Could you describe a significant challenge you faced in that role and how you overcame it?"
        elif "skills" in user_lower or "strength" in user_lower:
            return "Those are valuable strengths. How do you see those skills contributing to our team's upcoming projects?"
        else:
            return "Thank you for sharing that! What motivated you to apply for this particular position at our company?"
            
    elif scenario.id == "hotel_checkin":
        if "name" in user_lower or "booked" in user_lower or "reservation" in user_lower:
            return "I found your reservation right here. Your room is on the 5th floor with a wonderful city view. Here is your keycard! Would you like breakfast included?"
        else:
            return "Certainly! May I please have your ID card or passport to complete the registration process?"
            
    elif scenario.id == "restaurant_order":
        if "water" in user_lower or "coffee" in user_lower or "wine" in user_lower or "drink" in user_lower:
            return "Excellent choice. I will bring your drinks right away. Are you ready to order your main course, or would you like a few more minutes?"
        else:
            return "Sounds delicious! Would you like any side dishes or appetizers to go with that?"
            
    else:
        replies = [
            "That sounds really interesting! Tell me more about what you like most about that.",
            "I completely agree with you! How long have you been interested in that?",
            "That's great! What are you planning to do next?"
        ]
        return random.choice(replies)

def get_chat_audio_dir() -> str:
    """Trả về đường dẫn tuyệt đối của thư mục static/audio/chat"""
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    chat_audio_dir = os.path.join(base_dir, "static", "audio", "chat")
    os.makedirs(chat_audio_dir, exist_ok=True)
    return chat_audio_dir

def clean_tts_text(raw_text: str) -> str:
    """Loại bỏ markdown và dấu ngoặc kép thừa để TTS không bị lỗi parse"""
    import re
    cleaned = re.sub(r'[*_~`#]', '', raw_text)
    cleaned = cleaned.strip('"\' \n\r\t')
    return cleaned

async def _save_edge_tts_file(text: str, voice: str, path: str):
    comm = edge_tts.Communicate(text, voice)
    await comm.save(path)

def generate_bot_audio(text: str, voice: str = "en-US-JennyNeural") -> Optional[str]:
    """Sinh file âm thanh mp3 giọng người bản xứ bằng Edge Neural TTS và trả về URL tĩnh"""
    cleaned = clean_tts_text(text)
    if not cleaned:
        return None
    try:
        import concurrent.futures
        chat_audio_dir = get_chat_audio_dir()
        filename = f"bot_{uuid.uuid4().hex[:12]}.mp3"
        filepath = os.path.join(chat_audio_dir, filename)

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(asyncio.run, _save_edge_tts_file(cleaned, voice, filepath))
            future.result(timeout=12)

        if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
            return f"/static/audio/chat/{filename}"
        return None
    except Exception as e:
        print(f"[Warning] Failed to generate bot audio: {e}")
        return None

def start_conversation(db: Session, user_id: int, scenario_id: str) -> Conversation:
    scenario = get_scenario_by_id(scenario_id)
    if not scenario:
        scenario_title = "English Practice Conversation"
        starter = "Hello! Let's practice English together today."
        voice = "en-US-JennyNeural"
    else:
        scenario_title = scenario.title
        starter = scenario.starter_message
        voice = SCENARIO_VOICES.get(scenario_id, "en-US-JennyNeural")

    conversation = Conversation(
        user_id=user_id,
        scenario_title=scenario_title,
        fluency_score=75.0
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    # Thêm tin nhắn khởi động từ Bot kèm giọng nói
    starter_audio_url = generate_bot_audio(starter, voice=voice)
    bot_msg = ChatMessage(
        conversation_id=conversation.id,
        sender=ChatSenderEnum.bot,
        message_text=starter,
        audio_url=starter_audio_url
    )
    db.add(bot_msg)
    db.commit()

    return conversation

def send_chat_message(
    db: Session,
    conversation_id: int,
    user_id: int,
    message_text: str,
    audio_url: Optional[str] = None
) -> Optional[ChatMessageResponse]:
    conv = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.user_id == user_id
    ).first()
    if not conv:
        return None

    # 1. Lưu tin nhắn người dùng
    user_msg = ChatMessage(
        conversation_id=conv.id,
        sender=ChatSenderEnum.user,
        message_text=message_text,
        audio_url=audio_url
    )
    db.add(user_msg)
    db.commit()

    # 2. Lấy lịch sử hội thoại gần nhất
    history = db.query(ChatMessage).filter(
        ChatMessage.conversation_id == conv.id
    ).order_by(ChatMessage.created_at.asc()).all()

    # Tìm kịch bản tương ứng
    matched_scenario = None
    voice = "en-US-JennyNeural"
    for s_id, s in SCENARIOS.items():
        if s.title == conv.scenario_title:
            matched_scenario = s
            voice = SCENARIO_VOICES.get(s_id, "en-US-JennyNeural")
            break
    if not matched_scenario:
        matched_scenario = SCENARIOS["daily_smalltalk"]
        voice = SCENARIO_VOICES["daily_smalltalk"]

    # 3. Tính điểm lưu loát và cập nhật hội thoại
    new_fluency = calculate_fluency_score(message_text, len(history))
    conv.fluency_score = round((conv.fluency_score + new_fluency) / 2, 1)
    db.commit()

    # 4. Sinh câu trả lời của AI Bot qua Gemini
    bot_reply_text = generate_bot_reply(matched_scenario, history, message_text)

    # 5. Sinh âm thanh giọng nói của Bot
    bot_audio_url = generate_bot_audio(bot_reply_text, voice=voice)

    bot_msg = ChatMessage(
        conversation_id=conv.id,
        sender=ChatSenderEnum.bot,
        message_text=bot_reply_text,
        audio_url=bot_audio_url
    )
    db.add(bot_msg)
    db.commit()
    db.refresh(bot_msg)

    return ChatMessageResponse.model_validate(bot_msg)

def send_chat_voice_message(
    db: Session,
    conversation_id: int,
    user_id: int,
    audio_bytes: bytes,
    original_filename: str
) -> Optional[ChatVoiceTurnResponse]:
    """
    Xử lý hội thoại thoại (Voice-to-Voice):
    1. Lưu file âm thanh người dùng
    2. Nhận diện giọng nói sang văn bản với Whisper ASR
    3. Sinh câu trả lời của AI Bot qua Gemini
    4. Sinh file âm thanh giọng nói của Bot qua Edge TTS
    5. Lưu và trả về cả 2 lượt nói (User & Bot) kèm âm thanh
    """
    conv = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.user_id == user_id
    ).first()
    if not conv:
        return None

    # 1. Lưu file âm thanh của người dùng
    chat_audio_dir = get_chat_audio_dir()
    ext = os.path.splitext(original_filename)[1] or ".wav"
    user_filename = f"user_{uuid.uuid4().hex[:12]}{ext}"
    user_filepath = os.path.join(chat_audio_dir, user_filename)

    with open(user_filepath, "wb") as f:
        f.write(audio_bytes)
    user_audio_url = f"/static/audio/chat/{user_filename}"

    # 2. Tiền xử lý chuẩn hóa âm thanh (16kHz mono, cắt khoảng lặng)
    proc_filepath = preprocess_audio(user_filepath)

    # 3. Nhận diện giọng nói với Whisper ASR (Ưu tiên Colab GPU, fallback Local)
    try:
        from app.services.pronunciation_service import transcribe_speech
        transcribed_text, _ = transcribe_speech(proc_filepath)
    except Exception as e:
        print(f"[Warning] Transcription failed: {e}")
        transcribed_text = ""

    finally:
        if proc_filepath != user_filepath and os.path.exists(proc_filepath):
            try:
                os.remove(proc_filepath)
            except Exception:
                pass

    if not transcribed_text:
        transcribed_text = "(Không nhận diện được giọng nói rõ ràng)"

    # 3. Lưu tin nhắn User
    user_msg = ChatMessage(
        conversation_id=conv.id,
        sender=ChatSenderEnum.user,
        message_text=transcribed_text,
        audio_url=user_audio_url
    )
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    # 4. Tìm kịch bản và giọng Bot
    history = db.query(ChatMessage).filter(
        ChatMessage.conversation_id == conv.id
    ).order_by(ChatMessage.created_at.asc()).all()

    matched_scenario = None
    voice = "en-US-JennyNeural"
    for s_id, s in SCENARIOS.items():
        if s.title == conv.scenario_title:
            matched_scenario = s
            voice = SCENARIO_VOICES.get(s_id, "en-US-JennyNeural")
            break
    if not matched_scenario:
        matched_scenario = SCENARIOS["daily_smalltalk"]
        voice = SCENARIO_VOICES["daily_smalltalk"]

    # 5. Cập nhật điểm lưu loát
    new_fluency = calculate_fluency_score(transcribed_text, len(history))
    conv.fluency_score = round((conv.fluency_score + new_fluency) / 2, 1)
    db.commit()

    # 6. Sinh câu trả lời của AI Bot qua Gemini
    bot_reply_text = generate_bot_reply(matched_scenario, history, transcribed_text)

    # 7. Sinh âm thanh giọng nói của Bot qua Edge TTS
    bot_audio_url = generate_bot_audio(bot_reply_text, voice=voice)

    bot_msg = ChatMessage(
        conversation_id=conv.id,
        sender=ChatSenderEnum.bot,
        message_text=bot_reply_text,
        audio_url=bot_audio_url
    )
    db.add(bot_msg)
    db.commit()
    db.refresh(bot_msg)

    return ChatVoiceTurnResponse(
        conversation_id=conv.id,
        user_message=ChatMessageResponse.model_validate(user_msg),
        bot_message=ChatMessageResponse.model_validate(bot_msg),
        fluency_score=conv.fluency_score
    )

