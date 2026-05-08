# Lựa Chọn Sửa Pipeline Mới

> Tình trạng: Pipeline mới (`narrative/pipeline.py`) gặp lỗi khi viết chương 7 — WriterNode tạo phân tích thay vì chương truyện, BeatPlanner tạo 0 beats, Editor+Critic mất >10 phút.

---

## Option A: Sửa Prompt Triệt Để

**Mô tả**: Giữ nguyên cấu trúc 7 nodes, viết lại prompt cho WriterNode và BeatPlannerNode để buộc LLM viết đúng.

**Thay đổi cần làm**:
- WriterNode prompt: Thêm `=== CÁC CHƯƠNG TRƯỚC ===` vào context, buộc viết chương liền mạch
- BeatPlannerNode prompt: Thêm plot outline + tóm tắt chương trước để tạo beats đúng
- Giữ EditorNode + CriticNode + MemoryUpdaterNode
- Giảm `max_tokens` Editor và Critic để nhanh hơn (4000 → 2500)

**Ưu điểm**:
- Pipeline vẫn đầy đủ features (edit, critic, memory)
- Chất lượng chương cao nhất

**Nhược điểm**:
- Vẫn chậm (~8-10 phút/chương)
- Phụ thuộc vào BeatPlanner hoạt động đúng
- Cần nhiều thay đổi code

**Phù hợp nếu**: Bạn muốn chất lượng cao nhất, không ngại đợi lâu.

---

## Option B: Simplify Pipeline

**Mô tả**: Bỏ BeatPlanner + Editor + Critic. Chỉ giữ 3 nodes: ContextBuilder → Writer → Publisher.

**Thay đổi cần làm**:
- Xóa BeatPlannerNode khỏi pipeline flow
- Xóa EditorNode khỏi pipeline flow
- Xóa CriticNode khỏi pipeline flow
- ContextBuilder lấy thêm previous chapters vào context
- Writer viết 1 lần duy nhất với prompt mạnh (không chia beats)
- Publisher lưu DB và trigger Astro build

**Ưu điểm**:
- Rất nhanh (~2-3 phút/chương)
- Ít điểm lỗi
- Phù hợp viết 200 chương liên tục

**Nhược điểm**:
- Không có edit/critic layer
- Không có memory updater (hoặc chạy async sau)
- Chất lượng phụ thuộc hoàn toàn vào Writer

**Phù hợp nếu**: Bạn muốn tốc độ nhanh, viết liên tục 200 chương.

---

## Option C: Dùng Pipeline Cũ Làm Engine

**Mô tả**: `orchestrator/novel_pipeline.py` viết chương → PublisherNode lưu vào DB. Tận dụng code đã test kỹ.

**Thay đổi cần làm**:
- Sửa `orchestrator/novel_pipeline.py` để sau khi ghi file JSON, cũng gọi `db.create_chapter()`
- Hoặc: chạy pipeline cũ xong → script migrate chapter từ file JSON vào DB
- Astro đọc từ DB như hiện tại
- Vẫn giữ DB-First cho Astro, chỉ dùng pipeline cũ làm "engine viết"

**Ưu điểm**:
- Pipeline cũ đã viết 6 chương tốt, ổn định
- StoryBible, SceneBeats, ConsistencyChecker đều hoạt động
- Nhanh hơn pipeline mới

**Nhược điểm**:
- Vi phạm Rule 3 trong `AGENTS.md` (pipeline cũ không phải production)
- Duy trì 2 codebase
- Khó bảo trì lâu dài

**Phù hợp nếu**: Bạn muốn có chương 7 ngay lập tức, không cần sửa pipeline mới.

---

## Khuyến nghị

| Ưu tiên | Lựa chọn | Lý do |
|---------|----------|-------|
| Chất lượng cao nhất | **A** | Đầy đủ edit + critic |
| Tốc độ nhanh nhất | **B** | Viết 200 chương liên tục |
| Có chương ngay | **C** | Pipeline cũ đã ổn định |
