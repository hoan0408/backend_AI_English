import os
import uuid
import asyncio
import random
import json
import re
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
import edge_tts
from app.core.config import settings
from app.core.audio_utils import preprocess_audio
from app.models.chat import Conversation, ChatMessage, ChatSenderEnum
from app.schemas.chat import (
    ScenarioItem,
    ChatMessageResponse,
    ChatMessageFeedback,
    ConversationDetailResponse,
    ChatVoiceTurnResponse
)

SCENARIO_VOICES: Dict[str, str] = {
    "free_chat": "en-US-JennyNeural",             # Emma - Trợ lý & Bạn đồng hành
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
    # 0. Default Free Conversation
    "free_chat": ScenarioItem(
        id="free_chat",
        title="Trò chuyện tự do (Free Chat)",
        description="Giao tiếp tự do cùng Emma, thoải mái hỏi đáp mọi thắc mắc và trò chuyện về bất kỳ chủ đề nào bạn muốn.",
        bot_role="Emma - Friendly AI English Companion (Bạn đồng hành AI)",
        user_role="Learner (Người học)",
        starter_message="Hi there! I'm Emma, your English speaking partner. Feel free to ask me anything or chat about whatever is on your mind today! How are you doing?",
        category="daily"
    ),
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
        
        import concurrent.futures
        candidate_models = ["gemini-3-flash-preview", "gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-3.5-flash-lite"]
        for model_name in candidate_models:
            def _call_scenario(m=model_name):
                return client.models.generate_content(
                    model=m,
                    contents=prompt,
                    config=config
                )

            try:
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                    future = executor.submit(_call_scenario)
                    res = future.result(timeout=8.0)

                if res and res.text:
                    data = extract_json_object(res.text)
                    if data and isinstance(data, dict):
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
            except Exception as m_err:
                err_msg = f"{type(m_err).__name__}: {m_err}" if str(m_err) else type(m_err).__name__
                print(f"[Warning] Custom scenario model {model_name} failed: {err_msg}")
                continue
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

def to_chat_message_response(msg: ChatMessage, user_feedback: Optional[Dict[str, Any]] = None) -> ChatMessageResponse:
    """Chuyển đổi ChatMessage DB Model sang ChatMessageResponse Pydantic kèm bóc tách feedback & translation"""
    res = ChatMessageResponse(
        id=msg.id,
        conversation_id=msg.conversation_id,
        sender=msg.sender,
        message_text=msg.message_text,
        audio_url=msg.audio_url,
        feedback_json=getattr(msg, "feedback_json", None),
        created_at=msg.created_at
    )
    fb_raw = getattr(msg, "feedback_json", None)
    if fb_raw:
        try:
            data = json.loads(fb_raw)
            if msg.sender in (ChatSenderEnum.user, "user"):
                needs_imp = data.get("needs_improvement", False)
                res.feedback = ChatMessageFeedback(
                    needs_improvement=needs_imp,
                    original_phrase=data.get("original_phrase", "") if needs_imp else "",
                    recommended_phrase=data.get("recommended_phrase", "") if needs_imp else "",
                    explanation=data.get("explanation", "") if needs_imp else ""
                )
            else:
                res.translation_vi = data.get("translation_vi")
                res.suggested_answer = data.get("suggested_answer")
        except Exception:
            pass

    if user_feedback:
        needs_imp = user_feedback.get("needs_improvement", False)
        res.user_feedback = ChatMessageFeedback(
            needs_improvement=needs_imp,
            original_phrase=user_feedback.get("original_phrase", "") if needs_imp else "",
            recommended_phrase=user_feedback.get("recommended_phrase", "") if needs_imp else "",
            explanation=user_feedback.get("explanation", "") if needs_imp else ""
        )
    return res

STARTER_META: Dict[str, Dict[str, str]] = {
    "free_chat": {
        "translation_vi": "Xin chào! Mình là Emma, bạn đồng hành luyện tiếng Anh của bạn. Bạn cứ thoải mái hỏi mình bất kỳ điều gì hoặc trò chuyện về bất cứ chuyện gì hôm nay nhé! Bạn đang cảm thấy thế nào?",
        "suggested_answer": "Hi Emma! I'm doing great. Could you help me practice some daily English?"
    },
    "daily_smalltalk": {
        "translation_vi": "Chào bạn! Tuần này của bạn thế nào rồi? Có kế hoạch gì thú vị cho cuối tuần chưa?",
        "suggested_answer": "My week has been going great! I'm planning to relax with friends this weekend."
    },
    "coffee_shop": {
        "translation_vi": "Xin chào! Chào mừng đến với The Daily Roast. Hôm nay tôi có thể lấy đồ uống gì cho bạn?",
        "suggested_answer": "Hi! Could I please get an iced latte with oat milk?"
    },
    "asking_directions": {
        "translation_vi": "Xin lỗi, trông bạn có vẻ đang cần tìm đường. Bạn đang muốn đi đến đâu?",
        "suggested_answer": "Excuse me, could you tell me how to get to the central train station?"
    },
    "hotel_checkin": {
        "translation_vi": "Xin chào buổi chiều, chào mừng đến với Grand Palace Hotel! Tôi có thể hỗ trợ thủ tục đặt phòng của bạn thế nào?",
        "suggested_answer": "Hi! I have a reservation under the name John Smith."
    },
    "restaurant_order": {
        "translation_vi": "Xin chào buổi tối! Chào mừng đến với Bistro Paris. Bạn muốn dùng chút đồ uống trước hay xem thực đơn đặc biệt?",
        "suggested_answer": "Good evening! I'd love a glass of sparkling water, and then we're ready to order."
    },
    "airport_customs": {
        "translation_vi": "Xin chào. Vui lòng cho tôi xem hộ chiếu và xác nhận đặt vé máy bay của bạn. Hôm nay bạn bay đến đâu?",
        "suggested_answer": "Here is my passport and booking. I'm traveling to London for a vacation."
    },
    "shopping_store": {
        "translation_vi": "Xin chào! Chào mừng bạn. Tôi có thể giúp bạn tìm thứ gì hôm nay không?",
        "suggested_answer": "Hi, I'm looking for a warm jacket in size medium."
    }
}

def fallback_chat_turn_intelligence(scenario: ScenarioItem, conversation_history: List[ChatMessage], latest_user_msg: str) -> Dict[str, Any]:
    user_lower = latest_user_msg.lower().strip()
    words = user_lower.split()
    word_count = len(words)

    needs_improvement = False
    original_phrase = ""
    recommended_phrase = ""
    explanation = ""

    if user_lower in ["ok", "okay", "fine", "good", "yep", "yeah"]:
        needs_improvement = True
        original_phrase = latest_user_msg
        recommended_phrase = "I'm okay, thank you."
        explanation = "Để trả lời cho câu hỏi hỏi thăm, bạn nên dùng một câu hoàn chỉnh như \"I'm okay, thank you.\" thay vì chỉ nói cộc lốc một từ."
    elif user_lower in ["how would", "how was", "how about", "what if"]:
        needs_improvement = True
        original_phrase = latest_user_msg
        recommended_phrase = "How was it?"
        explanation = f"'{latest_user_msg}' là câu chưa hoàn chỉnh và chưa rõ nghĩa trong ngữ cảnh này. Bạn nên nói đầy đủ như 'How was it?' (Nó thế nào?)."
    elif word_count <= 2 and not user_lower.startswith(("hello", "hi", "good morning", "good evening", "goodbye", "bye", "thanks", "thank you")):
        needs_improvement = True
        original_phrase = latest_user_msg
        recommended_phrase = f"I think {latest_user_msg}."
        explanation = "Hãy luyện tập diễn đạt bằng một câu có đầy đủ chủ ngữ và vị ngữ để câu nói tự nhiên và trôi chảy hơn."
    elif "ask me another question" in user_lower:
        needs_improvement = False
    
    # Bot reply
    if "ask me another question" in user_lower or "another question" in user_lower:
        bot_reply = "Okay! What is your favorite food or favorite dish?"
        bot_translation_vi = "Được chứ! Món ăn hoặc nền ẩm thực yêu thích của bạn là gì?"
        suggested_answer = "I like pizza very much because it is delicious."
    elif scenario.id == "job_interview":
        if "experience" in user_lower or "worked" in user_lower or "years" in user_lower:
            bot_reply = "That's impressive experience! Could you describe a significant challenge you faced in that role and how you overcame it?"
            bot_translation_vi = "Đó là kinh nghiệm rất ấn tượng! Bạn có thể mô tả một thử thách lớn bạn từng gặp và cách bạn vượt qua không?"
            suggested_answer = "One big challenge was managing tight deadlines, so I prioritized tasks and communicated closely with the team."
        else:
            bot_reply = "Thank you for sharing that! What motivated you to apply for this particular position at our company?"
            bot_translation_vi = "Cảm ơn bạn đã chia sẻ! Điều gì đã thúc đẩy bạn ứng tuyển vào vị trí này tại công ty chúng tôi?"
            suggested_answer = "I was inspired by your company's innovative projects and strong culture."
    elif scenario.id == "hotel_checkin":
        bot_reply = "I found your reservation right here. Your room is on the 5th floor with a wonderful city view. Would you like breakfast included?"
        bot_translation_vi = "Tôi đã tìm thấy thông tin đặt phòng của bạn. Phòng ở tầng 5 với tầm nhìn thành phố tuyệt đẹp. Bạn có muốn bao gồm bữa sáng không?"
        suggested_answer = "Yes, please include breakfast for my stay."
    elif scenario.id == "restaurant_order":
        bot_reply = "Excellent choice. I will bring your drinks right away. Are you ready to order your main course now?"
        bot_translation_vi = "Lựa chọn tuyệt vời. Tôi sẽ mang đồ uống lên ngay. Bạn đã sẵn sàng gọi món chính chưa?"
        suggested_answer = "Yes, I would like to order the grilled salmon, please."
    else:
        bot_reply = "That's great! Feel free to ask me anything you'd like to know, or we can chat about your day."
        bot_translation_vi = "Thật tuyệt! Bạn cứ thoải mái hỏi mình bất cứ điều gì nhé, hoặc chúng ta có thể trò chuyện về một ngày của bạn."
        suggested_answer = "Could you tell me how to improve my English speaking fluency?"

    user_feedback_data = {"needs_improvement": needs_improvement}
    if needs_improvement:
        user_feedback_data["original_phrase"] = original_phrase
        user_feedback_data["recommended_phrase"] = recommended_phrase
        user_feedback_data["explanation"] = explanation

    return {
        "bot_reply": bot_reply,
        "bot_translation_vi": bot_translation_vi,
        "suggested_answer": suggested_answer,
        "user_feedback": user_feedback_data
    }

def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None
    clean = text.strip()
    try:
        return json.loads(clean)
    except Exception:
        pass

    m = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", clean)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass

    start = clean.find("{")
    end = clean.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(clean[start:end+1])
        except Exception:
            pass

    # Regex extraction as ultimate safeguard (safe non-crashing pattern)
    reply = re.search(r'"bot_reply"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', clean)
    trans = re.search(r'"bot_translation_vi"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', clean)
    sugg = re.search(r'"suggested_answer"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"', clean)
    if reply:
        return {
            "bot_reply": reply.group(1),
            "bot_translation_vi": trans.group(1) if trans else "",
            "suggested_answer": sugg.group(1) if sugg else "",
            "user_feedback": {"needs_improvement": False}
        }
    return None

def generate_chat_turn_intelligence(scenario: ScenarioItem, conversation_history: List[ChatMessage], latest_user_msg: str) -> Dict[str, Any]:
    """Sinh toàn bộ phản hồi hội thoại, bản dịch tiếng Việt, gợi ý câu trả lời và phân tích sư phạm lỗi câu trong 1 lần gọi Gemini với tốc độ cao"""
    client = get_gemini_client()
    if client:
        try:
            from google.genai import types
            
            if not scenario or not getattr(scenario, "id", None) or scenario.id in ["free_chat", "default"]:
                system_instruction = (
                    "You are Emma, a friendly, intelligent, and helpful English conversation AI companion and coach. "
                    "The learner is conversing freely with you ('hỏi gì trả lời nấy'). Answer whatever questions they ask directly, accurately, and naturally. "
                    "If they chat casually or discuss life, work, hobbies, or English tips, converse warmly and engagingly. Do NOT force any specific roleplay scenario (such as hotel receptionist or doctor) unless the user explicitly asks for one.\n"
                    "1. Direct & natural conversational response: Reply directly to what the user asks or says in 1-3 spoken English sentences in 'bot_reply'. Answer questions directly. If user says 'Ask me another question', ask a fresh interesting conversational question.\n"
                    "2. 'bot_translation_vi': Accurate natural Vietnamese translation of bot_reply.\n"
                    "3. 'suggested_answer': A full, natural sample English answer the learner can say next.\n"
                    "4. RIGOROUS SPOKEN ENGLISH EVALUATION in 'user_feedback':\n"
                    "   Actively evaluate the user's latest message for grammatical correctness, natural phrasing, and completeness.\n"
                    "   - Mark 'needs_improvement': true if the user's message:\n"
                    "     * Is too brief, abrupt, or a single-word fragment (e.g. 'Yes', 'Yes?', 'Good', 'No') when a full polite sentence is expected.\n"
                    "     * Contains grammar errors, wrong prepositions, wrong verb tense, awkward structure, or word choice issues.\n"
                    "     * Is unnatural in conversational English.\n"
                    "     Provide:\n"
                    '     "original_phrase": "the exact words to improve",\n'
                    '     "recommended_phrase": "the natural, native-like sentence to say instead",\n'
                    '     "explanation": "1 concise sentence in Vietnamese explaining the issue and why the recommendation is better"\n'
                    "   - Mark 'needs_improvement': false ONLY if the user's sentence is fully formed, natural, and grammatically correct.\n\n"
                    "Return valid JSON:\n"
                    "{\n"
                    '  "bot_reply": "Your 1-3 sentence direct English reply",\n'
                    '  "bot_translation_vi": "Bản dịch tiếng Việt",\n'
                    '  "suggested_answer": "Câu trả lời mẫu tự nhiên",\n'
                    '  "user_feedback": {\n'
                    '    "needs_improvement": false\n'
                    '  }\n'
                    "}"
                )
            else:
                system_instruction = (
                    f"You are an expert English conversation coach and roleplaying as {scenario.bot_role} in an English practice session '{scenario.title}'. "
                    f"The learner is playing {scenario.user_role}.\n"
                    "1. Roleplay response: Reply naturally in 1-2 spoken English sentences in 'bot_reply'. "
                    "If user says 'Ask me another question', ask a fresh interesting question.\n"
                    "2. 'bot_translation_vi': Accurate natural Vietnamese translation of bot_reply.\n"
                    "3. 'suggested_answer': A full, natural sample English answer the learner can say next.\n"
                    "4. RIGOROUS SPOKEN ENGLISH EVALUATION in 'user_feedback':\n"
                    "   Actively evaluate the user's latest message for grammatical correctness, natural phrasing, and completeness.\n"
                    "   - Mark 'needs_improvement': true if the user's message:\n"
                    "     * Is too brief, abrupt, or a single-word fragment (e.g. 'Yes', 'Yes?', 'Good', 'No') when a full polite sentence is expected.\n"
                    "     * Contains grammar errors, wrong prepositions, wrong verb tense, awkward structure, or word choice issues.\n"
                    "     * Is unnatural in conversational English.\n"
                    "     Provide:\n"
                    '     "original_phrase": "the exact words to improve",\n'
                    '     "recommended_phrase": "the natural, native-like sentence to say instead",\n'
                    '     "explanation": "1 concise sentence in Vietnamese explaining the issue and why the recommendation is better"\n'
                    "   - Mark 'needs_improvement': false ONLY if the user's sentence is fully formed, natural, and grammatically correct.\n\n"
                    "Return valid JSON:\n"
                    "{\n"
                    '  "bot_reply": "Your 1-2 sentence English reply",\n'
                    '  "bot_translation_vi": "Bản dịch tiếng Việt",\n'
                    '  "suggested_answer": "Câu trả lời mẫu tự nhiên",\n'
                    '  "user_feedback": {\n'
                    '    "needs_improvement": false\n'
                    '  }\n'
                    "}"
                )
            
            dialogue_lines = []
            for msg in conversation_history[-6:]:
                sender_str = msg.sender.value if hasattr(msg.sender, "value") else str(msg.sender)
                sender_name = "Bot" if sender_str.lower() == "bot" else "User"
                dialogue_lines.append(f"{sender_name}: {msg.message_text}")
            dialogue_lines.append(f"User: {latest_user_msg}")
            
            full_prompt = f"{system_instruction}\n\nRecent Conversation:\n" + "\n".join(dialogue_lines) + f"\n\nJSON Output:"
            
            config = types.GenerateContentConfig(
                max_output_tokens=600,
                temperature=0.6,
                response_mime_type="application/json"
            )
            
            import concurrent.futures

            # Tối ưu tốc độ phản hồi: Ưu tiên model siêu tốc sub-second (gemini-3.1-flash-lite & gemini-3.5-flash-lite)
            candidate_models = ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3-flash-preview"]
            for model_name in candidate_models:
                def _call_gemini_turn(m=model_name):
                    return client.models.generate_content(
                        model=m,
                        contents=full_prompt,
                        config=config
                    )

                try:
                    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                        future = executor.submit(_call_gemini_turn)
                        response = future.result(timeout=2.8)

                    if response and response.text and response.text.strip():
                        data = extract_json_object(response.text)
                        if data and "bot_reply" in data and "user_feedback" in data:
                            uf = data["user_feedback"]
                            # Đảm bảo nếu câu nói chuẩn (needs_improvement=False) thì không lưu trữ phân tích thừa
                            if not uf.get("needs_improvement", False):
                                data["user_feedback"] = {"needs_improvement": False}
                            return data
                except Exception as m_err:
                    err_msg = f"{type(m_err).__name__}: {m_err}" if str(m_err) else type(m_err).__name__
                    print(f"[Warning] Chatbot intelligence Gemini model {model_name} attempt failed or timed out: {err_msg}")
                    continue
        except Exception as e:
            print(f"[Warning] Chatbot intelligence Gemini API failed: {e}")

    # Fallback nếu API gặp trục trặc
    return fallback_chat_turn_intelligence(scenario, conversation_history, latest_user_msg)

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

_tts_pool = None

def get_tts_pool():
    global _tts_pool
    if _tts_pool is None:
        import concurrent.futures
        _tts_pool = concurrent.futures.ThreadPoolExecutor(max_workers=3)
    return _tts_pool

def generate_bot_audio(text: str, voice: str = "en-US-JennyNeural", wait: bool = False) -> Optional[str]:
    """Sinh file âm thanh mp3 giọng người bản xứ bằng Edge Neural TTS (chạy ngầm không block API)"""
    cleaned = clean_tts_text(text)
    if not cleaned:
        return None
    try:
        chat_audio_dir = get_chat_audio_dir()
        filename = f"bot_{uuid.uuid4().hex[:12]}.mp3"
        filepath = os.path.join(chat_audio_dir, filename)

        pool = get_tts_pool()
        future = pool.submit(asyncio.run, _save_edge_tts_file(cleaned, voice, filepath))
        if wait:
            future.result(timeout=2.0)
            if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
                return f"/static/audio/chat/{filename}"
            return None
        # Trả về URL ngay lập tức cho client, file được ghi ngầm trong background thread
        return f"/static/audio/chat/{filename}"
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
    elif scenario_id and scenario_id not in ["custom", "", "none", "free_chat", "default"]:
        scenario = generate_custom_scenario(scenario_id)
        voice = "en-US-JennyNeural"
    # 4. Fallback mặc định: Trò chuyện tự do
    else:
        scenario = SCENARIOS["free_chat"]
        voice = SCENARIO_VOICES["free_chat"]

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
    starter_info = STARTER_META.get(scenario.id, {
        "translation_vi": "Xin chào! Rất vui được gặp bạn hôm nay. Bạn cảm thấy thế nào?",
        "suggested_answer": "Hello! It's nice to meet you. I'm doing great today!"
    })
    bot_msg = ChatMessage(
        conversation_id=conversation.id,
        sender=ChatSenderEnum.bot,
        message_text=starter,
        audio_url=starter_audio_url,
        feedback_json=json.dumps(starter_info, ensure_ascii=False)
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

    # 4. Sinh trí tuệ phản hồi & phân tích câu người dùng qua Gemini
    intel = generate_chat_turn_intelligence(matched_scenario, history, message_text)
    user_feedback = intel.get("user_feedback", {})
    bot_reply_text = intel.get("bot_reply", "That's good! What did you do today?")
    bot_translation_vi = intel.get("bot_translation_vi", "")
    suggested_answer = intel.get("suggested_answer", "")

    # Cập nhật feedback_json cho user_msg
    user_msg.feedback_json = json.dumps(user_feedback, ensure_ascii=False)
    db.commit()

    # 5. Sinh âm thanh giọng nói của Bot
    bot_audio_url = generate_bot_audio(bot_reply_text, voice=voice)

    bot_msg = ChatMessage(
        conversation_id=conv.id,
        sender=ChatSenderEnum.bot,
        message_text=bot_reply_text,
        audio_url=bot_audio_url,
        feedback_json=json.dumps({
            "translation_vi": bot_translation_vi,
            "suggested_answer": suggested_answer
        }, ensure_ascii=False)
    )
    db.add(bot_msg)
    db.commit()
    db.refresh(bot_msg)

    return to_chat_message_response(bot_msg, user_feedback=user_feedback)

def send_chat_voice_message(
    db: Session,
    conversation_id: int,
    user_id: int,
    audio_bytes: bytes,
    original_filename: str,
    transcribed_text: Optional[str] = None
) -> Optional[ChatVoiceTurnResponse]:
    """
    Xử lý hội thoại thoại (Voice-to-Voice):
    1. Lưu file âm thanh người dùng
    2. Sử dụng văn bản đã nhận diện từ client (siêu tốc 0ms) hoặc Whisper ASR dự phòng
    3. Sinh câu trả lời của AI Bot qua Gemini kèm phân tích câu & gợi ý
    4. Sinh file âm thanh giọng nói của Bot qua Edge TTS
    5. Lưu và trả về cả 2 lượt nói (User & Bot) kèm âm thanh
    """
    conv = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.user_id == user_id
    ).first()
    if not conv:
        return None

    # 1. Tự động sửa lỗi header WebM nếu client gửi thừa bytes rác đầu file (EBML header auto-repair)
    if original_filename.lower().endswith(".webm") and not audio_bytes.startswith(b"\x1a\x45\xdf\xa3"):
        ebml_pos = audio_bytes.find(b"\x1a\x45\xdf\xa3")
        if ebml_pos > 0:
            print(f"[Audio Auto-Repair] Tìm thấy header WebM tại byte {ebml_pos}, tự động cắt bỏ {ebml_pos} bytes thừa đầu file.")
            audio_bytes = audio_bytes[ebml_pos:]

    chat_audio_dir = get_chat_audio_dir()
    ext = os.path.splitext(original_filename)[1] or ".wav"
    user_filename = f"user_{uuid.uuid4().hex[:12]}{ext}"
    user_filepath = os.path.join(chat_audio_dir, user_filename)

    with open(user_filepath, "wb") as f:
        f.write(audio_bytes)
    user_audio_url = f"/static/audio/chat/{user_filename}"

    # 2. Sử dụng văn bản trực tiếp từ client nếu có để bỏ qua thời gian chạy Whisper (~2-3s)
    user_spoken_text = (transcribed_text or "").strip()
    if not user_spoken_text:
        try:
            from app.services.pronunciation_service import transcribe_speech
            user_spoken_text, _ = transcribe_speech(user_filepath)
        except Exception as e:
            print(f"[Warning] Transcription failed: {e}. Trying FFmpeg conversion to WAV...")
            # Fallback nếu container WebM bị lỗi: dùng ffmpeg convert sang WAV 16kHz mono chuẩn
            try:
                wav_filepath = user_filepath + ".wav"
                import subprocess
                subprocess.run(
                    ["ffmpeg", "-y", "-i", user_filepath, "-ar", "16000", "-ac", "1", wav_filepath],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3
                )
                if os.path.exists(wav_filepath) and os.path.getsize(wav_filepath) > 0:
                    from app.services.pronunciation_service import transcribe_speech
                    user_spoken_text, _ = transcribe_speech(wav_filepath)
                    try: os.remove(wav_filepath)
                    except: pass
            except Exception as ffmpeg_err:
                print(f"[Warning] FFmpeg audio conversion fallback failed: {ffmpeg_err}")
                user_spoken_text = ""

    if not user_spoken_text:
        user_spoken_text = "(Không nhận diện được giọng nói rõ ràng)"

    # 3. Lưu tin nhắn User
    user_msg = ChatMessage(
        conversation_id=conv.id,
        sender=ChatSenderEnum.user,
        message_text=user_spoken_text,
        audio_url=user_audio_url
    )
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    # 4. Tìm kịch bản và giọng Bot
    history = db.query(ChatMessage).filter(
        ChatMessage.conversation_id == conv.id
    ).order_by(ChatMessage.created_at.asc()).all()

    # Tìm kịch bản tương ứng hoặc tạo kịch bản động từ scenario_title
    matched_scenario, voice = get_scenario_for_conversation(conv.scenario_title)

    # 5. Cập nhật điểm lưu loát
    new_fluency = calculate_fluency_score(user_spoken_text, len(history))
    conv.fluency_score = round((conv.fluency_score + new_fluency) / 2, 1)
    db.commit()

    # 6. Sinh trí tuệ phản hồi & phân tích câu người dùng qua Gemini
    intel = generate_chat_turn_intelligence(matched_scenario, history, user_spoken_text)
    user_feedback = intel.get("user_feedback", {})
    bot_reply_text = intel.get("bot_reply", "That's good! What did you do today?")
    bot_translation_vi = intel.get("bot_translation_vi", "")
    suggested_answer = intel.get("suggested_answer", "")

    user_msg.feedback_json = json.dumps(user_feedback, ensure_ascii=False)
    db.commit()

    # 7. Sinh âm thanh giọng nói của Bot qua Edge TTS
    bot_audio_url = generate_bot_audio(bot_reply_text, voice=voice)

    bot_msg = ChatMessage(
        conversation_id=conv.id,
        sender=ChatSenderEnum.bot,
        message_text=bot_reply_text,
        audio_url=bot_audio_url,
        feedback_json=json.dumps({
            "translation_vi": bot_translation_vi,
            "suggested_answer": suggested_answer
        }, ensure_ascii=False)
    )
    db.add(bot_msg)
    db.commit()
    db.refresh(bot_msg)

    return ChatVoiceTurnResponse(
        conversation_id=conv.id,
        user_message=to_chat_message_response(user_msg),
        bot_message=to_chat_message_response(bot_msg, user_feedback=user_feedback),
        fluency_score=conv.fluency_score
    )

