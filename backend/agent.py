import os
import sys
import json
import logging
import asyncio
from dotenv import load_dotenv

# Set up paths and environment
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

load_dotenv(os.path.join(backend_dir, ".env"))

# Import plugins at top-level on main thread so LiveKit registers them properly
from livekit.plugins import google
from livekit.plugins.google.realtime import RealtimeModel as GoogleRealtimeModel
from livekit.agents import (
    AgentServer,
    AgentSession,
    Agent,
    JobContext,
    inference,
    io,
)
from livekit.agents.voice import room_io
from livekit.agents.voice.agent_session import (
    UserInputTranscribedEvent,
    ConversationItemAddedEvent,
)

logger = logging.getLogger("livekit-agent")
logging.basicConfig(level=logging.INFO)
# Tắt bớt cảnh báo loop_monitor quá nhạy trên Windows để log sạch sẽ
logging.getLogger("livekit.agents.telemetry").setLevel(logging.ERROR)

server = AgentServer(
    ws_url=os.getenv("LIVEKIT_URL"),
    api_key=os.getenv("LIVEKIT_API_KEY"),
    api_secret=os.getenv("LIVEKIT_API_SECRET"),
    num_idle_processes=2,  # Giữ 2 tiến trình warm-up sẵn để luân phiên nhận cuộc gọi ngay lập tức, không độ trễ
)

DEFAULT_INSTRUCTIONS = """You are Emma, a friendly, encouraging, and natural English speaking tutor.
You are having a real-time, hands-free phone conversation with an English learner.
Guidelines:
1. Speak in natural, everyday American English.
2. Keep responses brief and conversational (1 to 2 short sentences), just like in a phone call.
3. Encourage the learner to speak more by asking friendly follow-up questions.
4. If the learner makes a grammar or pronunciation mistake, rephrase it gently and naturally in your response without making them feel embarrassed.
5. If the learner speaks Vietnamese, reply warmly in simple English and help them say it in English.
6. Do not use bullet points, markdown formatting, emojis, or sound like a lecture. Speak as a real human friend."""


class StreamingTranscriptForwarder(io.TextOutput):
    """
    Chuyển tiếp từng từ/token thời gian thực (real-time streaming text delta)
    từ Gemini Live sang WebRTC Data Channel để client hiển thị phụ đề chạy ngay khi AI đang nói
    ('nói đến đâu hiển thị đến đấy', không phải đợi nói xong cả câu).
    """
    def __init__(self, room, next_in_chain: io.TextOutput | None = None):
        super().__init__(label="StreamingTranscriptForwarder", next_in_chain=next_in_chain)
        self.room = room
        self.current_sentence = ""

    async def capture_text(self, text: str) -> None:
        if self.next_in_chain:
            try:
                await self.next_in_chain.capture_text(text)
            except Exception:
                pass
        if text:
            self.current_sentence += text
            payload = json.dumps({
                "type": "transcript",
                "sender": "bot",
                "text": self.current_sentence,
                "is_final": False
            })
            if hasattr(self.room, "local_participant") and self.room.local_participant:
                try:
                    asyncio.create_task(self.room.local_participant.publish_data(payload.encode("utf-8")))
                except Exception:
                    pass

    def flush(self) -> None:
        if self.next_in_chain:
            try:
                self.next_in_chain.flush()
            except Exception:
                pass

    def reset(self) -> None:
        self.current_sentence = ""


@server.rtc_session(agent_name="emma-tutor")
async def entrypoint(ctx: JobContext):
    logger.info(f"Agent dispatched to room: {ctx.room.name}")
    await ctx.connect()

    instructions = DEFAULT_INSTRUCTIONS
    if ctx.room.metadata:
        try:
            meta = json.loads(ctx.room.metadata)
            topic = meta.get("topic")
            scenario = meta.get("scenario")
            if topic:
                instructions += f"\nSpecific topic for today: {topic}."
            if scenario:
                instructions += f"\nRole-play scenario: {scenario}."
        except Exception as e:
            logger.warning(f"Failed to parse room metadata: {e}")

    # Use Google Realtime Gemini Model or LiveKit Inference
    gemini_key = os.getenv("GEMINI_API_KEY")
    try:
        if gemini_key:
            llm_model = GoogleRealtimeModel(
                model="gemini-3.8-live",
                api_key=gemini_key,
                voice="Aoede",
                instructions=instructions,
            )
        else:
            llm_model = inference.RealtimeModel(
                model="google/gemini-3.8-live",
                voice="Aoede",
            )
    except Exception as e:
        logger.error(f"Error initializing Google RealtimeModel: {e}, falling back to inference")
        llm_model = inference.RealtimeModel(
            model="google/gemini-3.8-live",
            voice="Aoede",
        )

    session = AgentSession(
        llm=llm_model,
    )

    # Gắn hook StreamingTranscriptForwarder trước khi đăng ký các event handler
    forwarder = StreamingTranscriptForwarder(ctx.room, next_in_chain=session.output.transcription)
    session.output.transcription = forwarder

    # 1. Nhận diện giọng nói của người dùng theo thời gian thực (User speech streaming)
    @session.on("user_input_transcribed")
    def on_user_transcribed(event: UserInputTranscribedEvent):
        if event.transcript:
            # Khi người dùng bắt đầu nói, reset bộ đệm của bot để lượt thoại tiếp theo bắt đầu trọn vẹn từ đầu
            forwarder.reset()
            data = json.dumps({
                "type": "transcript",
                "sender": "user",
                "text": event.transcript,
                "is_final": False
            })
            if hasattr(ctx.room, "local_participant") and ctx.room.local_participant:
                try:
                    asyncio.create_task(ctx.room.local_participant.publish_data(data.encode("utf-8")))
                except Exception:
                    pass

    # 2. Phát câu hoàn chỉnh duy nhất khi hội thoại hoàn tất một lượt thoại (Item added)
    @session.on("conversation_item_added")
    def on_item_added(event: ConversationItemAddedEvent):
        item = event.item
        text = getattr(item, "text_content", "") or getattr(item, "raw_text_content", "")
        role = str(getattr(item, "role", "assistant")).lower()
        sender = "bot" if role in ("assistant", "agent") else "user"
        if text and text.strip():
            data = json.dumps({
                "type": "transcript",
                "sender": sender,
                "text": text.strip(),
                "is_final": True
            })
            if hasattr(ctx.room, "local_participant") and ctx.room.local_participant:
                try:
                    asyncio.create_task(ctx.room.local_participant.publish_data(data.encode("utf-8")))
                except Exception:
                    pass
        if sender == "bot":
            forwarder.reset()

    # Start session and connect to room
    # close_on_disconnect=False: Ngăn chặn Agent tự ngắt khi mic hoặc mạng của client dao động tạm thời
    await session.start(
        agent=Agent(instructions=instructions),
        room=ctx.room,
        room_input_options=room_io.RoomInputOptions(close_on_disconnect=False),
    )

    @session.on("agent_state_changed")
    def on_agent_state_changed(event):
        state_str = str(getattr(event, "new_state", "")).lower()
        if "speaking" in state_str:
            # Giữ nguyên phụ đề đang tích luỹ, không xóa bộ đệm để không bị mất các từ đầu câu
            payload = json.dumps({
                "type": "turn_start",
                "sender": "bot"
            })
            if hasattr(ctx.room, "local_participant") and ctx.room.local_participant:
                try:
                    asyncio.create_task(ctx.room.local_participant.publish_data(payload.encode("utf-8")))
                except Exception:
                    pass

    logger.info("Emma agent is ready and active in room.")

    # Tự động gửi câu chào mở đầu để kích hoạt luồng âm thanh Gemini Multimodal Live tức thì,
    # vừa giải quyết triệt để lỗi inactivity timeout (1008), vừa xác nhận kết nối đàm thoại 2 chiều với học viên
    try:
        session.generate_reply(
            instructions="Greet the learner warmly in 1 short, cheerful sentence to start today's English conversation (e.g. 'Hi there! I'm Emma, ready whenever you are. What would you like to chat about today?')."
        )
    except Exception as e:
        logger.warning(f"Could not generate initial greeting: {e}")

if __name__ == "__main__":
    from livekit.agents import cli
    if len(sys.argv) == 1:
        sys.argv.append("dev")
    cli.run_app(server)
