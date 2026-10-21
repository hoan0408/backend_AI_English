"""
Script to seed ~3000 high-frequency English-Vietnamese vocabulary words into MySQL dictionary_words table.
Uses:
1. Top frequency words list from Google 10,000 English words.
2. Accurate IPA, parts of speech, and Vietnamese meanings from the standard English-Vietnamese dictionary dataset.
"""
import sys
import os
import urllib.request
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.core.database import SessionLocal
from app.models.dictionary import DictionaryWord

POS_MAP = {
    'danh từ': 'noun',
    'động từ': 'verb',
    'tính từ': 'adjective',
    'phó từ': 'adverb',
    'trạng từ': 'adverb',
    'giới từ': 'preposition',
    'liên từ': 'conjunction',
    'thán từ': 'exclamation',
    'đại từ': 'pronoun',
    'nội động từ': 'verb',
    'ngoại động từ': 'verb',
}

def clean_pos(raw_pos: str) -> str:
    low = raw_pos.strip().lower()
    for vi_pos, en_pos in POS_MAP.items():
        if vi_pos in low:
            return en_pos
    return 'noun'

def seed_3000():
    print("=" * 60, flush=True)
    print("Starting Seeding ~3000 Vocabulary Words into Database...", flush=True)
    print("=" * 60, flush=True)

    db = SessionLocal()

    try:
        # 1. Tải danh sách từ hiện có trong CSDL để tránh trùng lặp
        existing_words = {r[0].strip().lower() for r in db.query(DictionaryWord.word).all() if r[0]}
        print(f"Loaded {len(existing_words)} existing words from DB.", flush=True)

        # 2. Tải danh sách từ tần suất cao (top 5000)
        print("Fetching top common English words...", flush=True)
        url_freq = 'https://raw.githubusercontent.com/first20hours/google-10000-english/master/google-10000-english-usa.txt'
        req_freq = urllib.request.Request(url_freq, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req_freq, timeout=12) as r:
            freq_words = [line.decode('utf-8').strip().lower() for line in r.readlines()[:4800] if len(line.strip()) > 1]
        freq_set = set(freq_words)
        print(f"Loaded {len(freq_set)} common words target.", flush=True)

        # 3. Đọc từ điển Anh-Việt chuẩn và trích xuất dữ liệu
        print("Streaming standard English-Vietnamese dictionary...", flush=True)
        url_dict = 'https://raw.githubusercontent.com/manhminno/English-Vietnamese-Dictionary/master/data/english-vietnamese.txt'
        req_dict = urllib.request.Request(url_dict, headers={'User-Agent': 'Mozilla/5.0'})

        extracted = {}

        with urllib.request.urlopen(req_dict, timeout=30) as r:
            current_word = None
            current_ipa = ''
            current_pos = 'noun'
            current_meanings = []
            current_example = ''
            current_ex_trans = ''

            for raw_line in r:
                line = raw_line.decode('utf-8', errors='ignore').strip()
                if line.startswith('@'):
                    # Lưu từ trước nếu thuộc danh sách cần nạp
                    if current_word and current_word in freq_set and current_meanings:
                        if current_word not in existing_words and current_word not in extracted:
                            meaning_str = '; '.join(current_meanings[:3])
                            extracted[current_word] = DictionaryWord(
                                word=current_word,
                                ipa=current_ipa,
                                part_of_speech=current_pos,
                                meaning_vi=meaning_str,
                                definition_en=f"English vocabulary: {current_word}.",
                                example_sentence=current_example or f"We frequently use the word '{current_word}' in daily English.",
                                example_translation=current_ex_trans or f"Chúng ta thường xuyên sử dụng từ '{current_word}' trong tiếng Anh hàng ngày.",
                                level='B1'
                            )
                            if len(extracted) >= 3000:
                                break

                    # Phân tích từ mới: @word /ipa/
                    parts = line[1:].strip().split('/', 2)
                    current_word = parts[0].strip().lower()
                    current_ipa = f"/{parts[1].strip()}/" if len(parts) > 1 and parts[1].strip() else ''
                    current_pos = 'noun'
                    current_meanings = []
                    current_example = ''
                    current_ex_trans = ''
                elif line.startswith('*'):
                    current_pos = clean_pos(line[1:])
                elif line.startswith('-'):
                    m = line[1:].strip().split(';')[0].strip()
                    if m and len(m) < 80:
                        current_meanings.append(m)
                elif line.startswith('='):
                    ex_parts = line[1:].strip().split('+', 1)
                    if len(ex_parts) == 2 and not current_example:
                        current_example = ex_parts[0].strip()
                        current_ex_trans = ex_parts[1].strip()

        print(f"Extracted {len(extracted)} valid new words to insert.", flush=True)

        # 4. Lưu vào CSDL theo từng batch (500 từ/batch)
        to_add_list = list(extracted.values())
        batch_size = 500
        total_inserted = 0

        for i in range(0, len(to_add_list), batch_size):
            batch = to_add_list[i:i + batch_size]
            db.add_all(batch)
            db.commit()
            total_inserted += len(batch)
            print(f"  -> Saved batch: {total_inserted}/{len(to_add_list)} words...", flush=True)

        total_in_db = db.query(DictionaryWord).count()
        print("=" * 60, flush=True)
        print(f"[SUCCESS] Finished seeding vocabulary!", flush=True)
        print(f"  - Newly inserted: {total_inserted} words", flush=True)
        print(f"  - Total words now in database: {total_in_db} words", flush=True)
        print("=" * 60, flush=True)

    except Exception as e:
        db.rollback()
        print(f"[ERROR] Seeding failed: {e}", file=sys.stderr, flush=True)
        raise e
    finally:
        db.close()

if __name__ == '__main__':
    seed_3000()

