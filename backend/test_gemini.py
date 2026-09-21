from google import genai
from app.core.config import settings
import json

client = genai.Client(api_key=settings.GEMINI_API_KEY.strip())

# 1. Test Chat
chat_res = client.models.generate_content(
    model='gemini-3.6-flash',
    contents='You are a hotel receptionist. The user says: Hello, I would like to check in. Respond naturally in 1-2 sentences in English.'
)
print('Chat test response:', chat_res.text.strip())

# 2. Test Structured JSON Writing
writing_prompt = """You are an expert IELTS examiner and English Grammar Correction specialist.
Analyze this student writing: "i has a apple and he go to school untill teh night"

Return ONLY a valid JSON object matching this schema:
{
  "overall_score": 40,
  "estimated_band": "4.5",
  "corrected_text": "I have an apple and he goes to school until the night.",
  "errors": [
    {
      "error_type": "Grammar",
      "original_fragment": "has",
      "corrected_fragment": "have",
      "explanation": "Giải thích lỗi bằng tiếng Việt"
    }
  ],
  "vocabulary_suggestions": ["suggestion 1"]
}"""

writing_res = client.models.generate_content(
    model='gemini-3.6-flash',
    contents=writing_prompt,
    config={'response_mime_type': 'application/json'}
)
parsed = json.loads(writing_res.text)
print('Writing test JSON parsed successfully!')
print('Overall score:', parsed.get('overall_score'))
print('Band:', parsed.get('estimated_band'))
print('Corrected text:', parsed.get('corrected_text'))
print('Errors found:', len(parsed.get('errors', [])))

