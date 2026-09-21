import random
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.chat import Conversation, ChatMessage, ChatSenderEnum
from app.schemas.chat import ScenarioItem, ChatMessageResponse, ConversationDetailResponse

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

def generate_bot_reply(scenario: ScenarioItem, conversation_history: List[ChatMessage], latest_user_msg: str) -> str:
    """Sinh phản hồi từ AI Bot qua Gemini, OpenAI hoặc kịch bản mô phỏng tương tác"""
    # 1. Sử dụng Google Gemini nếu có GEMINI_API_KEY
    if settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip():
        try:
            from google import genai
            client = genai.Client(api_key=settings.GEMINI_API_KEY.strip())
            
            system_instruction = (
                f"You are roleplaying as {scenario.bot_role} in an English learning session titled '{scenario.title}'. "
                f"The user is playing the role of {scenario.user_role}. "
                f"Respond naturally, concisely (1-3 sentences), encouraging the learner to practice speaking English. "
                f"Keep the dialogue engaging, friendly, and appropriate to the scenario."
            )
            
            dialogue_lines = []
            for msg in conversation_history[-6:]:
                sender_str = msg.sender.value if hasattr(msg.sender, "value") else str(msg.sender)
                sender_name = "Bot" if sender_str.lower() == "bot" else "User"
                dialogue_lines.append(f"{sender_name}: {msg.message_text}")
            dialogue_lines.append(f"User: {latest_user_msg}")
            
            full_prompt = f"{system_instruction}\n\nRecent Conversation:\n" + "\n".join(dialogue_lines) + f"\n\n{scenario.bot_role}:"
            
            response = client.models.generate_content(
                model="gemini-3.6-flash",
                contents=full_prompt
            )
            if response.text and response.text.strip():
                return response.text.strip()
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

def start_conversation(db: Session, user_id: int, scenario_id: str) -> Conversation:
    scenario = get_scenario_by_id(scenario_id)
    if not scenario:
        scenario_title = "English Practice Conversation"
        starter = "Hello! Let's practice English together today."
    else:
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

    # Thêm tin nhắn khởi động từ Bot
    bot_msg = ChatMessage(
        conversation_id=conversation.id,
        sender=ChatSenderEnum.bot,
        message_text=starter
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
) -> ChatMessageResponse:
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
    for s in SCENARIOS.values():
        if s.title == conv.scenario_title:
            matched_scenario = s
            break
    if not matched_scenario:
        matched_scenario = SCENARIOS["daily_smalltalk"]

    # 3. Tính điểm lưu loát và cập nhật hội thoại
    new_fluency = calculate_fluency_score(message_text, len(history))
    conv.fluency_score = round((conv.fluency_score + new_fluency) / 2, 1)
    db.commit()

    # 4. Sinh câu trả lời của AI Bot
    bot_reply_text = generate_bot_reply(matched_scenario, history, message_text)
    bot_msg = ChatMessage(
        conversation_id=conv.id,
        sender=ChatSenderEnum.bot,
        message_text=bot_reply_text
    )
    db.add(bot_msg)
    db.commit()
    db.refresh(bot_msg)

    return ChatMessageResponse.model_validate(bot_msg)

