#!/usr/bin/env python3
"""
Write novel chapters 2 and 3 with short prompts to avoid API timeout.
"""
import json
import re
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

from llm_client import MultiLLMClient
from novel_publisher import NovelPublisher
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR

NOVEL_DIR = CONTENT_DIR / 'novels' / 'default'
CHAPTERS_DIR = NOVEL_DIR / "chapters"

def load_chapter_1():
    with open(CHAPTERS_DIR / "chapter_001.json", "r", encoding="utf-8") as f:
        return json.load(f)

def write_chapter(chapter_num: int, title: str, prompt: str, system: str = "") -> dict:
    llm = MultiLLMClient()
    print(f"[CH{chapter_num}] Calling API...")
    result = llm.generate(prompt, system=system, temperature=0.9)
    
    if not result or len(result) < 500:
        print(f"[CH{chapter_num}] FAILED: response too short ({len(result) if result else 0} chars)")
        return {}
    
    # Clean up
    result = result.strip()
    if result.startswith("```"):
        result = re.sub(r'^```[a-zA-Z]*\n?', '', result)
        result = re.sub(r'\n```$', '', result)
        result = result.strip()
    
    # Extract title from content
    match = re.search(r'Chương\s+\d+[:：]\s*(.+)', result, re.IGNORECASE)
    extracted_title = match.group(1).strip() if match else title
    
    chapter_data = {
        "chapter_number": chapter_num,
        "title": extracted_title,
        "content": result,
        "word_count": len(result),
        "published_at": datetime.now().isoformat(),
    }
    
    filepath = CHAPTERS_DIR / f"chapter_{chapter_num:03d}.json"
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(chapter_data, f, ensure_ascii=False, indent=2)
    print(f"[CH{chapter_num}] Saved: {filepath} ({chapter_data['word_count']} chars)")
    return chapter_data


def main():
    CHAPTERS_DIR.mkdir(parents=True, exist_ok=True)
    ch1 = load_chapter_1()
    
    system_prompt = """Bạn là tiểu thuyết gia chuyên viết webnovel tiếng Việt thể loại MẠT THẾ SINH TỒN + CAO VÕ.
Quy tắc: Độ dài 3500-4500 ký tự. 12-18 đoạn. Có cảnh chiến đấu, nội tâm, đối thoại sắc bén. Kết bằng hook mạnh. KHÔNG dùng tiếng Trung/Anh. KHÔNG có tóm tắt cuối."""

    # --- Chapter 2 ---
    prompt_ch2 = f"""Tiếp nối Chương 1:

Tóm tắt Chương 1: Trần Linh (nữ, 22 tuổi, sinh viên ĐH Bách Khoa) tỉnh dậy trong phòng ký túc xá nữ 302. Zombie bên ngoài. Cô dùng gậy bóng chày chiến đấu. Hệ thống [Hệ Thống Tu Luyện Võ Đạo] kích hoạt. Chỉ số: Sức mạnh 8, Nhanh nhẹn 9, Thể chất 7, Tinh thần 12. Nhiệm vụ đầu tiên: Sống sót 24 giờ.

Yêu cầu Chương 2 - "Ký Túc Xá Tử Thần":
1. Trần Linh đập nát đầu zombie đầu tiên xông vào phòng. Mô tả chi tiết cảm giác đánh nát sọ, máu bắn tung tóe, mùi hôi thối.
2. Dọn dẹp tầng 3 ký túc xá: tìm thức ăn, nước uống, băng gạc, vũ khí (dao bếp, búa). Cô lục từng phòng, đối mặt 2-3 zombie rải rác.
3. Lên tầng 4, đụng độ đàn zombie đông hơn (5-6 con). Cô dùng chiến thuật: dụ từng con, đánh lén, không đánh trực diện.
4. Phát hiện phòng 408 có tiếng động lạ — không phải zombie. Một cô gái tên Mai đang trốn trong tủ quần áo, run rẩy.
5. Mai kể: cô và Hân (bạn cùng phòng Linh) đã chạy lên tầng 4 khi zombie xuất hiện. Hân bị cắn. Mai trốn được.
6. Hệ thống thông báo nhiệm vụ hoàn thành "Sống sót 6 giờ", thưởng: kỹ năng [Quan Sát Tinh Tế] — nhìn thấy điểm yếu của đối thủ trong 3 giây.
7. Kết chương: Từ cửa sổ tầng 4, Linh nhìn xuống khuôn viên trường. Cô thấy một bóng ngườ đang chạy nhanh như báo giữa đám zombie — không phải zombie bình thường. Đó là... con ngườ? Hay thứ gì khác?

Format: Chương 2: [Tên chương]. Viết liền mạch, không có phần tóm tắt hay kết luận.
"""

    ch2 = write_chapter(2, "Ký Túc Xá Tử Thần", prompt_ch2, system_prompt)
    if not ch2:
        print("Chapter 2 failed. Stopping.")
        return
    
    # --- Chapter 3 ---
    prompt_ch3 = f"""Tiếp nối Chương 2:

Tóm tắt: Trần Linh dọn sạch tầng 3-4 ký túc xá, cứu được Mai. Nhận kỹ năng [Quan Sát Tinh Tế]. Nhìn xuống khuôn viên thấy một bóng ngườ chạy nhanh bất thường giữa đám zombie.

Yêu cầu Chương 3 - "Khuôn Viên Chết Chóc":
1. Linh và Mai quyết định rời ký túc xá. Họ leo xuống bằng ống nước phía sau (mô tả cảm giác tay đau nhức, gió thổi, tiếng zombie gầm dưới chân).
2. Xuống đất, họ lặng lẽ di chuyển qua bãi cỏ. Linh dùng [Quan Sát Tinh Tế] phát hiện một zombie đang nấp sau thùng rác — đánh lén trước khi nó lao ra.
3. Đến siêu thị mini trong khuôn viên. Bên trong tối om, có mùi thối rữa. Họ tìm đồ ăn khô, nước suối, bật lửa, đèn pin.
4. Bất ngờ: một con zombie TO GẤP ĐÔI BÌNH THƯỜNG xông ra từ kho hàng. Đây là BIẾN DỊ THỂ đầu tiên — da dày như da trâu, móng vuốt dài 20cm, chạy nhanh hơn ngườ bình thường.
5. Cao trào chiến đấu: Linh dùng [Quan Sát Tinh Tế] thấy điểm yếu ở gáy (da mỏng). Cô dùng chiến thuật dụ nó đâm đầu vào kệ sắt, rồi nhảy lên đâm dao vào gáy. Mô tả từng giây phút căng thẳng.
6. Sau trận chiến, hệ thống thông báo: "Tiêu diệt Biến Dị Thể cấp 1 — Thực Thể Xác Sống". Thưởng: +5 điểm năng lượng, nâng cấp [Quan Sát Tinh Tế] lên cấp 2 (thờ gian 5 giây).
7. Khi họ chuẩn bị rời siêu thị, một tiếng súng nổ vang lên từ phía cổng trường. Rồi tiếng hét: "Cứu tôi!" — là giọng nữ. Linh nhìn Mai. Đi hay ở lại?

Format: Chương 3: [Tên chương]. Viết liền mạch, không có phần tóm tắt hay kết luận.
"""

    ch3 = write_chapter(3, "Khuôn Viên Chết Chóc", prompt_ch3, system_prompt)
    if not ch3:
        print("Chapter 3 failed. Stopping.")
        return
    
    # Update story bible
    bible_path = NOVEL_DIR / "story_bible.json"
    with open(bible_path, "r", encoding="utf-8") as f:
        bible = json.load(f)
    bible["meta"]["chapters_written"] = 3
    bible["meta"]["updated_at"] = datetime.now().isoformat()
    with open(bible_path, "w", encoding="utf-8") as f:
        json.dump(bible, f, ensure_ascii=False, indent=2)
    
    # Publish
    print("[PUBLISH] Rebuilding HTML...")
    publisher = NovelPublisher()
    publisher.rebuild_all()
    print("[DONE] Chapters 2 & 3 published.")

if __name__ == "__main__":
    main()