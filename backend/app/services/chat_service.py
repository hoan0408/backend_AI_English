import os
import uuid
import asyncio
import random
from typing import List, Dict, Any, Optional, Tuple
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
    # Work & Tech
    "job_interview": "en-US-AriaNeural",          # Nữ phỏng vấn viên chuyên nghiệp
    "tech_interview": "en-US-GuyNeural",          # Nam kỹ sư trưởng phỏng vấn
    "business_meeting": "en-US-AriaNeural",       # Nữ quản lý dự án
    # Travel & Living
    "hotel_checkin": "en-US-JennyNeural",         # Nữ lễ tân khách sạn
    "restaurant_order": "en-US-GuyNeural",        # Nam bồi bàn
    "airport_customs": "en-US-ChristopherNeural", # Nam nhân viên hải quan sân bay
    "shopping_store": "en-US-JennyNeural",        # Nữ nhân viên bán hàng
    # Daily & Social
    "daily_smalltalk": "en-US-ChristopherNeural", # Nam bạn thân bản xứ
    "coffee_shop": "en-US-JennyNeural",           # Nữ barista quán cà phê
    "asking_directions": "en-US-GuyNeural",       # Nam người qua đường
    # Academic & Life
    "ielts_speaking": "en-US-AriaNeural",         # Nữ giám khảo IELTS
    "doctor_clinic": "en-US-GuyNeural"            # Nam bác sĩ đa khoa
}

SCENARIOS: Dict[str, ScenarioItem] = {
    # 1. Daily & Social
    "daily_smalltalk": ScenarioItem(
        id="daily_smalltalk",
        title="Casual Small Talk with a Friend (Hội thoại bạn bè thường ngày)",
        description="Trò chuyện thân mật về sở thích, thời tiết và kế hoạch cuối tuần.",
        bot_role="Native English Friend (Bạn người bản xứ)",
        user_role="Learner (Người học)",
        starter_message="Hey there! How has your week been going so far? Anything exciting planned for the weekend?",
        category="daily"
    ),
    "coffee_shop": ScenarioItem(
        id="coffee_shop",
        title="Ordering at a Coffee Shop (Gọi cà phê & Đồ uống)",
        description="Thực hành gọi đồ uống, chọn kích cỡ, loại sữa và bánh ngọt tại quán cà phê phong cách Âu Mỹ.",
        bot_role="Barista (Nhân viên pha chế)",
        user_role="Customer (Khách hàng)",
        starter_message="Hi there! Welcome to The Daily Roast. What can I get started for you today?",
        category="daily"
    ),
    "asking_directions": ScenarioItem(
        id="asking_directions",
        title="Asking for Directions (Hỏi đường phố & Đi lại)",
        description="Luyện hỏi đường đến ga tàu điện, bảo tàng và hiểu các chỉ dẫn rẽ trái, phải, đi thẳng.",
        bot_role="Local Pedestrian (Người dân địa phương nhiệt tình)",
        user_role="Lost Tourist (Du khách lạc đường)",
        starter_message="Excuse me, you look like you might need some help finding your way. Where are you heading?",
        category="daily"
    ),

    # 2. Travel & Hospitality
    "hotel_checkin": ScenarioItem(
        id="hotel_checkin",
        title="Hotel Check-in & Inquiries (Khách sạn & Đặt phòng)",
        description="Thực hành giao tiếp với lễ tân khách sạn để nhận phòng, hỏi pass Wi-Fi và tiện ích hồ bơi.",
        bot_role="Hotel Receptionist (Lễ tân khách sạn)",
        user_role="Guest (Khách lưu trú)",
        starter_message="Good afternoon, welcome to Grand Palace Hotel! How may I assist you with your reservation today?",
        category="travel"
    ),
    "restaurant_order": ScenarioItem(
        id="restaurant_order",
        title="Ordering at a Restaurant (Gọi món tại nhà hàng)",
        description="Luyện tập đặt bàn, chọn món khai vị, món chính, đồ uống và yêu cầu thanh toán hóa đơn.",
        bot_role="Waiter (Bồi bàn thân thiện)",
        user_role="Customer (Khách hàng)",
        starter_message="Good evening! Welcome to Bistro Paris. Would you like to start with something to drink or see our dinner specials?",
        category="travel"
    ),
    "airport_customs": ScenarioItem(
        id="airport_customs",
        title="Airport Check-in & Customs (Sân bay & Hải quan)",
        description="Đóng vai hành khách làm thủ tục ký gửi hành lý, nhận vé máy bay và trả lời câu hỏi xuất nhập cảnh.",
        bot_role="Customs & Check-in Officer (Nhân viên sân bay & hải quan)",
        user_role="Passenger (Hành khách)",
        starter_message="Good day. May I see your passport and flight booking confirmation, please? Where are you traveling today?",
        category="travel"
    ),
    "shopping_store": ScenarioItem(
        id="shopping_store",
        title="Shopping & Returning Items (Mua sắm & Đổi đồ)",
        description="Hỏi giá, tìm size vừa vặn, thử đồ và thương lượng chính sách đổi trả tại cửa hàng thời trang.",
        bot_role="Store Associate (Nhân viên tư vấn bán hàng)",
        user_role="Shopper (Người mua sắm)",
        starter_message="Hello! Looking for anything in particular today? We have a special promotion on all summer jackets.",
        category="travel"
    ),

    # 3. Work & Career
    "job_interview": ScenarioItem(
        id="job_interview",
        title="Job Interview (Phỏng vấn xin việc tổng quát)",
        description="Đóng vai ứng viên trả lời các câu hỏi phỏng vấn tiếng Anh về kinh nghiệm, điểm mạnh và điểm yếu.",
        bot_role="Interviewer (Nhà tuyển dụng chuyên nghiệp)",
        user_role="Candidate (Ứng viên)",
        starter_message="Hello and welcome! Thank you for taking the time to speak with me today. Could you please introduce yourself and tell me a bit about your background?",
        category="work"
    ),
    "tech_interview": ScenarioItem(
        id="tech_interview",
        title="Tech & Software Engineer Interview (Phỏng vấn IT / Lập trình viên)",
        description="Thực hành phỏng vấn kỹ thuật: chia sẻ về tech stack (Python, FastAPI, Vue.js), kinh nghiệm dự án và cách giải quyết bài toán kiến trúc.",
        bot_role="Tech Lead / Engineering Manager (Trưởng nhóm kỹ thuật)",
        user_role="Software Engineer (Lập trình viên)",
        starter_message="Hi! Great to connect with you. I see you have experience building web systems. Could you tell me about the most challenging project you've worked on recently?",
        category="work"
    ),
    "business_meeting": ScenarioItem(
        id="business_meeting",
        title="Project Meeting & Updates (Họp báo cáo tiến độ dự án)",
        description="Thảo luận công việc với đồng nghiệp quốc tế, cập nhật deadline, phân công nhiệm vụ và nêu khó khăn.",
        bot_role="Project Manager (Quản lý dự án quốc tế)",
        user_role="Team Member (Thành viên nhóm)",
        starter_message="Hi everyone, thanks for joining today's standup. Let's do a quick round: could you share what you accomplished yesterday and what's on your plate today?",
        category="work"
    ),

    # 4. Academic & Health
    "ielts_speaking": ScenarioItem(
        id="ielts_speaking",
        title="IELTS Speaking Mock Test (Luyện thi nói IELTS Part 2 & 3)",
        description="Luyện phản xạ thi IELTS với giám khảo bản xứ: nhận đề bài thuyết trình và trả lời các câu hỏi đào sâu tư duy.",
        bot_role="IELTS Examiner (Giám khảo khảo thí IELTS)",
        user_role="IELTS Test Taker (Thí sinh thi IELTS)",
        starter_message="Good morning. Welcome to the IELTS Speaking test. In this part, I'd like to ask you some questions about your hometown and daily habits. Are you ready?",
        category="academic"
    ),
    "doctor_clinic": ScenarioItem(
        id="doctor_clinic",
        title="Doctor & Clinic Visit (Khám bệnh & Hỏi triệu chứng)",
        description="Mô tả các triệu chứng mệt mỏi, đau đầu, dị ứng và nhận lời khuyên kê đơn từ bác sĩ.",
        bot_role="Doctor (Bác sĩ phòng khám)",
        user_role="Patient (Bệnh nhân)",
        starter_message="Hello there. Please have a seat. What brings you into the clinic today? How have you been feeling?",
        category="academic"
    )
}

def get_all_scenarios() -> List[ScenarioItem]:
    return list(SCENARIOS.values())

def get_scenario_by_id(scenario_id: str) -> Optional[ScenarioItem]:
    return SCENARIOS.get(scenario_id)

def add_custom_scenario(scenario: ScenarioItem, voice: str = "en-US-JennyNeural") -> ScenarioItem:
    """Thêm một kịch bản mới vào danh sách hệ thống"""
    SCENARIOS[scenario.id] = scenario
    SCENARIO_VOICES[scenario.id] = voice
    return scenario

def generate_custom_scenario(topic: str) -> ScenarioItem:
    """Sử dụng Gemini để tự động tạo vai trò, mô tả và câu chào mở đầu theo bất kỳ chủ đề nào người dùng yêu cầu"""
    client = get_gemini_client()
    cleaned_topic = topic.strip()
    
    fallback_item = ScenarioItem(
        id=f"custom_{uuid.uuid4().hex[:8]}",
        title=f"Custom: {cleaned_topic[:80]}",
        description=f"Thực hành giao tiếp tiếng Anh theo chủ đề: {cleaned_topic}",
        bot_role=f"A native English speaker knowledgeable about {cleaned_topic}",
        user_role="English Learner",
        starter_message=f"Hello! I'm excited to talk with you about {cleaned_topic}. What would you like to discuss first?",
        category="custom"
    )
    
    if not client:
        SCENARIOS[fallback_item.id] = fallback_item
        SCENARIO_VOICES[fallback_item.id] = "en-US-JennyNeural"
        return fallback_item
        
    try:
        from google.genai import types
        import json
        
        prompt = (
            f"You are an expert English conversation designer. The user wants to practice English with a custom topic: \"{cleaned_topic}\".\n"
            f"Generate a realistic English roleplay scenario in JSON format with exactly these keys:\n"
            f"- \"title\": A concise title in English and Vietnamese in parentheses (max 100 chars), e.g. \"Ordering Coffee at Starbucks (Gọi cà phê Starbucks)\"\n"
            f"- \"description\": Short explanation in Vietnamese (1 sentence) about what the learner will practice.\n"
            f"- \"bot_role\": The character role the AI will play in English, e.g. \"Starbucks Barista\"\n"
            f"- \"user_role\": The character role the learner will play in English, e.g. \"Customer\"\n"
            f"- \"starter_message\": A natural, welcoming opening line in English (1-2 sentences) by the bot to start the roleplay.\n"
            f"Return ONLY valid raw JSON without any markdown formatting or code blocks."
        )
        
        config = types.GenerateContentConfig(
            max_output_tokens=250,
            temperature=0.7
        )
        
        res = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config=config
        )
        
        if res and res.text:
            raw_text = res.text.strip()
            if raw_text.startswith("```"):
                raw_text = raw_text.split("\n", 1)[1]
            if raw_text.endswith("```"):
                raw_text = raw_text.rsplit("\n", 1)[0]
            data = json.loads(raw_text.strip())
            
            created_item = ScenarioItem(
                id=f"custom_{uuid.uuid4().hex[:8]}",
                title=data.get("title", f"Custom: {cleaned_topic[:60]}"),
                description=data.get("description", f"Thực hành giao tiếp tiếng Anh theo chủ đề: {cleaned_topic}"),
                bot_role=data.get("bot_role", "Native English Speaker"),
                user_role=data.get("user_role", "English Learner"),
                starter_message=data.get("starter_message", f"Hello! Let's talk about {cleaned_topic}."),
                category="custom"
            )
            SCENARIOS[created_item.id] = created_item
            SCENARIO_VOICES[created_item.id] = "en-US-JennyNeural"
            return created_item
    except Exception as e:
        print(f"[Warning] Failed to generate custom scenario with Gemini: {e}")
        
    SCENARIOS[fallback_item.id] = fallback_item
    SCENARIO_VOICES[fallback_item.id] = "en-US-JennyNeural"
    return fallback_item

def get_scenario_for_conversation(scenario_title: str) -> Tuple[ScenarioItem, str]:
    """Tìm kịch bản phù hợp từ 4 kịch bản mẫu, hoặc tạo kịch bản đóng vai động từ scenario_title"""
    for s_id, s in SCENARIOS.items():
        if s.title == scenario_title:
            return s, SCENARIO_VOICES.get(s_id, "en-US-JennyNeural")
            
    custom_scenario = ScenarioItem(
        id="custom",
        title=scenario_title,
        description=f"Thực hành giao tiếp tiếng Anh theo chủ đề: {scenario_title}",
        bot_role=f"A friendly native English partner discussing {scenario_title}",
        user_role="English Learner",
        starter_message=""
    )
    return custom_scenario, "en-US-JennyNeural"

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

def start_conversation(
    db: Session,
    user_id: int,
    scenario_id: Optional[str] = "custom",
    custom_topic: Optional[str] = None
) -> Conversation:
    scenario = None
    voice = "en-US-JennyNeural"

    # 1. Người dùng tự gõ chủ đề tùy ý (custom_topic)
    if custom_topic and custom_topic.strip():
        scenario = generate_custom_scenario(custom_topic.strip())
        voice = "en-US-JennyNeural"
    # 2. Chọn 1 trong các kịch bản có sẵn
    elif scenario_id and scenario_id in SCENARIOS:
        scenario = SCENARIOS[scenario_id]
        voice = SCENARIO_VOICES.get(scenario_id, "en-US-JennyNeural")
    # 3. scenario_id truyền vào trực tiếp là tên chủ đề mới
    elif scenario_id and scenario_id not in ["custom", "", "none"]:
        scenario = generate_custom_scenario(scenario_id)
        voice = "en-US-JennyNeural"
    # 4. Fallback mặc định
    else:
        scenario = SCENARIOS["daily_smalltalk"]
        voice = SCENARIO_VOICES["daily_smalltalk"]

    scenario_title = scenario.title
    starter = scenario.starter_message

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

    # Tìm kịch bản tương ứng hoặc tạo kịch bản động từ scenario_title
    matched_scenario, voice = get_scenario_for_conversation(conv.scenario_title)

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

    # 4. Tìm kịch bản tương ứng hoặc tạo kịch bản động từ scenario_title
    matched_scenario, voice = get_scenario_for_conversation(conv.scenario_title)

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

