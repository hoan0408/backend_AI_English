import os
import sys
import json

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def run_tests():
    print("==================================================")
    print("BAT DAU KIEM THU TOAN DIEN HE THONG FASTAPI & AI")
    print("==================================================")

    # 1. Health check
    print("\n[1] Kiem tra ket noi Database...")
    res = client.get("/api/v1/health/db")
    assert res.status_code == 200, f"DB Health failed: {res.text}"
    print("-> DB Health OK:", res.json()["status"], f"({len(res.json()['tables'])} tables)")

    # 2. Auth Flow: Register / Login
    print("\n[2] Kiem tra Dang ky / Dang nhap User...")
    user_payload = {
        "email": "learner_test@example.com",
        "password": "Password123!",
        "full_name": "Nguyen Van A",
        "target_level": "Beginner"
    }
    res = client.post("/api/v1/auth/register", json=user_payload)
    if res.status_code == 400:
        res = client.post("/api/v1/auth/login", json={"email": user_payload["email"], "password": user_payload["password"]})
    assert res.status_code == 200, f"Auth failed: {res.text}"
    token_data = res.json()
    token = token_data["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("-> Dang nhap thanh cong, da lay JWT Token!")

    # 3. Auth Flow: Profile & Target Level
    print("\n[3] Kiem tra Auth Profile & Cap nhat Target Level...")
    res = client.get("/api/v1/auth/me", headers=headers)
    assert res.status_code == 200
    user_profile = res.json()
    print("-> Current User:", user_profile["full_name"], f"({user_profile['email']})")

    res = client.put("/api/v1/auth/target-level", headers=headers, json={"target_level": "Intermediate"})
    assert res.status_code == 200
    print("-> Target Level cap nhat thanh cong:", res.json()["target_level"])

    # 4. Curriculum Flow
    print("\n[4] Kiem tra Curriculum (Topics, Lessons, Contents)...")
    res = client.get("/api/v1/curriculum/topics?level=Intermediate")
    assert res.status_code == 200
    topics = res.json()
    if not topics:
        topic_payload = {
            "title": "Giao tiep hang ngay",
            "level": "Intermediate",
            "description": "Cac chu de hoi thoai thuong gap",
            "icon_url": "https://example.com/icon.png"
        }
        res = client.post("/api/v1/curriculum/topics", json=topic_payload)
        assert res.status_code == 201
        topic_id = res.json()["id"]
    else:
        topic_id = topics[0]["id"]
    print(f"-> Topic ID: {topic_id}")

    # 5. Writing Assessment & GEC Flow
    print("\n[5] Kiem tra Cham & Sua loi Bai viet (Writing Assessment)...")
    essay_text = "i has a apple and he go to school untill teh night"
    writing_res = client.post(
        "/api/v1/writing/evaluate",
        headers=headers,
        json={"original_text": essay_text}
    )
    assert writing_res.status_code == 200, f"Writing evaluate failed: {writing_res.text}"
    w_data = writing_res.json()
    print(f"-> Diem bai viet: {w_data['overall_score']}/100 | Band du doan: {w_data['estimated_band']}")
    print(f"-> Ban viet lai hoan thien: '{w_data['corrected_text']}'")
    print(f"-> Phat hien {len(w_data['errors'])} loi chi tiet:")
    for err in w_data["errors"]:
        print(f"   * [{err['error_type']}] '{err['original_fragment']}' -> '{err['corrected_fragment']}': {err['explanation']}")

    # 6. Roleplay Chatbot Flow
    print("\n[6] Kiem tra Tro ly Chatbot Dong vai (Roleplay AI)...")
    scenarios_res = client.get("/api/v1/chat/scenarios")
    assert scenarios_res.status_code == 200
    scenarios = scenarios_res.json()
    print(f"-> Lay thanh cong {len(scenarios)} kich ban dong vai:")
    for sc in scenarios:
        print(f"   - {sc['title']} (Bot: {sc['bot_role']})")

    # Start conversation
    start_conv = client.post(
        "/api/v1/chat/conversations",
        headers=headers,
        json={"scenario_id": "job_interview"}
    )
    assert start_conv.status_code == 201
    conv_data = start_conv.json()
    conv_id = conv_data["id"]
    print(f"-> Khoi tao hoi thoai ID {conv_id}. Bot starter: '{conv_data['messages'][0]['message_text']}'")

    # Send message
    send_res = client.post(
        f"/api/v1/chat/conversations/{conv_id}/messages",
        headers=headers,
        json={"message_text": "I have worked for three years as a software developer and I have strong experience in Python."}
    )
    assert send_res.status_code == 200
    bot_reply = send_res.json()
    print(f"-> AI Bot phan hoi: '{bot_reply['message_text']}'")

    # 7. Student Progress Dashboard Flow
    print("\n[7] Kiem tra Student Progress Dashboard...")
    dash_res = client.get("/api/v1/progress/dashboard", headers=headers)
    assert dash_res.status_code == 200
    dash_data = dash_res.json()
    print(f"-> Dashboard hoc vien: {dash_data['full_name']} (Trinh do: {dash_data['target_level']})")
    print(f"   + Speaking : {dash_data['speaking']['total_sessions']} phien | Diem TB: {dash_data['speaking']['average_score']} | F0: {dash_data['speaking']['average_pitch']} Hz")
    print(f"   + Writing  : {dash_data['writing']['total_essays']} bai viet | Diem TB: {dash_data['writing']['average_score']} | Band: {dash_data['writing']['estimated_band']}")
    print(f"   + Chatbot  : {dash_data['chat']['total_conversations']} hoi thoai | {dash_data['chat']['total_messages']} tin nhan | Fluency: {dash_data['chat']['average_fluency']}")
    print(f"   + Hoat dong gan nhat ({len(dash_data['recent_activities'])}):")
    for act in dash_data["recent_activities"][:3]:
        print(f"     * [{act['type']}] {act['title']} (Diem: {act['score']})")

    print("\n==================================================")
    print("TAT CA CAC MODULE GIAI DOAN 2 DEU HOAT DONG HOAN HAO!")
    print("==================================================")

if __name__ == "__main__":
    run_tests()
