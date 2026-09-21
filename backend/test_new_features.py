import sys
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def run_tests():
    print("==================================================")
    print("KIỂM THỬ 3 TÍNH NĂNG MỚI: TỪ ĐIỂN, FLASHCARD, QUIZ")
    print("==================================================")

    # 1. Test Dictionary
    print("\n[1] KIỂM TRA TỪ ĐIỂN (DICTIONARY)...")
    res = client.get("/api/v1/dictionary/search?q=colleague")
    assert res.status_code == 200, f"Search failed: {res.text}"
    words = res.json()
    print(f"-> Tìm kiếm thành công ({len(words)} kết quả):")
    for w in words:
        print(f"   * {w['word']} [{w['ipa']}] ({w['part_of_speech']}): {w['meaning_vi']}")

    # 2. Test Flashcard
    print("\n[2] KIỂM TRA FLASHCARDS (BỘ THẺ TỪ VỰNG)...")
    res = client.get("/api/v1/flashcards/decks")
    assert res.status_code == 200, f"Get decks failed: {res.text}"
    decks = res.json()
    print(f"-> Lấy thành công {len(decks)} bộ thẻ Flashcard:")
    for d in decks:
        print(f"   * Deck #{d['id']}: {d['title']} ({d['total_cards']} thẻ)")

    deck_id = decks[0]['id']
    res = client.get(f"/api/v1/flashcards/decks/{deck_id}")
    assert res.status_code == 200
    deck_detail = res.json()
    print(f"-> Chi tiết bộ thẻ #{deck_id} gồm {len(deck_detail['cards'])} thẻ:")
    for c in deck_detail['cards']:
        print(f"     - {c['word']} [{c['ipa']}]: {c['meaning']}")

    # 3. Test Quizzes
    print("\n[3] KIỂM TRA BÀI KIỂM TRA (QUIZZES & AUTO-GRADING)...")
    res = client.get("/api/v1/quizzes")
    assert res.status_code == 200
    quizzes = res.json()
    print(f"-> Lấy danh sách đề thi ({len(quizzes)} bài test):")
    for q in quizzes:
        print(f"   * Quiz #{q['id']}: {q['title']} (Điểm qua: {q['pass_score']}%)")

    quiz_id = quizzes[0]['id']
    res = client.get(f"/api/v1/quizzes/{quiz_id}")
    assert res.status_code == 200
    quiz_detail = res.json()
    print(f"-> Đề thi #{quiz_id} có {len(quiz_detail['questions'])} câu hỏi:")
    question = quiz_detail['questions'][0]
    print(f"   Câu 1: {question['question_text']}")
    correct_ans_id = None
    for a in question['answers']:
        print(f"     [Đáp án ID {a['id']}]: {a['answer_text']}")
        if a['answer_text'].lower() == 'colleague':
            correct_ans_id = a['id']

    # Test Nộp bài
    print("\n[4] TEST NỘP BÀI KIỂM TRA & CHẤM ĐIỂM TỰ ĐỘNG...")
    auth_res = client.post("/api/v1/auth/token", data={"username": "learner_test@example.com", "password": "Password123!"})
    token = auth_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    submit_payload = {
        "answers": [
            {
                "question_id": question["id"],
                "selected_answer_id": correct_ans_id
            }
        ],
        "time_spent_seconds": 35
    }
    sub_res = client.post(f"/api/v1/quizzes/{quiz_id}/submit", headers=headers, json=submit_payload)
    assert sub_res.status_code == 200, f"Submit failed: {sub_res.text}"
    sub_data = sub_res.json()
    print(f"-> Nộp bài thành công! Điểm: {sub_data['score']}/100 | Kết quả: {'ĐẠT (PASS)' if sub_data['is_passed'] else 'CHƯA ĐẠT'}")
    for d in sub_data["details"]:
        print(f"   * Câu: {d['question_text']}")
        print(f"     - Đã chọn : {d['selected_answer_text']} (Đúng: {d['is_correct']})")
        print(f"     - Lời giải: {d['explanation']}")

    # 4. Test Flashcard Review (Spaced Repetition)
    print("\n[5] TEST ÔN TẬP FLASHCARD THEO THUẬT TOÁN LEITNER SRS...")
    card_id = deck_detail['cards'][0]['id']
    rev_res = client.post(
        f"/api/v1/flashcards/cards/{card_id}/review",
        headers=headers,
        json={"is_remembered": True}
    )
    assert rev_res.status_code == 200
    rev_data = rev_res.json()
    print(f"-> Ôn tập thẻ '{deck_detail['cards'][0]['word']}':")
    print(f"   * Hộp ghi nhớ (Box Level): {rev_data['box_level']}/5")
    print(f"   * Số lần ôn tập: {rev_data['review_count']}")
    print(f"   * Thời gian cần ôn tập tiếp: {rev_data['next_review_at']}")

    print("\n==================================================")
    print("HOÀN TẤT KIỂM THỬ: TẤT CẢ 3 TÍNH NĂNG MỚI ĐÃ CHẠY HOÀN HẢO!")
    print("==================================================")

if __name__ == "__main__":
    run_tests()

