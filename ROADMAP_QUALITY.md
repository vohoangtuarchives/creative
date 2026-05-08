# Roadmap: Chất lượng cho Creative House (2026)

## Tình trạng hiện tại
- "Bản Trường" dừng tại chương 21/300
- Kiến trúc cũ: flat-file JSON + inline prompt + no RAG + no versioning

## Mục tiêu
- Không còn hallucination drift qua 300 chương
- Character consistency có kiểm soát
- Quality gate thực sự (retry nếu không đạt)
- Bible có thể diff/rollback

---

## Phase 1: Chống Hallucination (RAG + Bible Versioning)

### 1.1 Vector Store — Qdrant (self-hosted)
- **Lý do chọn Qdrant 2026**: Rust-based, performance tốt, dễ self-hosted, payload filtering mạnh
- **Deploy**: Docker container local
- **Collections**:
  - `novel_chapters`: lưu embedding từng chương + metadata (chapter_num, title, characters, arc)
  - `story_bible`: lưu embedding character profiles, world rules, plot points

### 1.2 Embedding Model — BGE-M3 (Ollama)
- **Lý do chọn BGE-M3 2026**: Best open-source multilingual, 100+ languages, hỗ trợ tiếng Việt, miễn phí self-hosted
- **Deploy**: Ollama pull `bge-m3` (~2GB RAM)
- **Fallback**: OpenAI text-embedding-3-small nếu cần speed

### 1.3 RAG Retrieval
- Trước khi viết chương N:
  1. Query = tóm tắt plot của chương N (từ outline)
  2. Retrieve top-3 chương liên quan (semantic similarity) từ Qdrant
  3. Retrieve character profiles liên quan
  4. Inject vào prompt context thay vì chỉ dùng story_bible.json tóm tắt

### 1.4 Bible Versioning
- Mỗi lần `bible.save()`, tạo snapshot `story_bible.vXXX.json`
- Giữ 50 snapshot gần nhất
- Có thể diff giữa 2 version để phát hiện drift

### 1.5 Character Consistency Checker
- Agent riêng, chạy SAU khi chapter viết xong
- Kiểm tra: "Nhân vật X có hành động mâu thuẫn với tính cách đã định nghĩa không?"
- Kiểm tra: "Có detail mới nào không khớp với chương trước không?"
- Score < 7/10 → flag để rewrite

---

## Phase 2: Quality Gate

### 2.1 EditorAgent nâng cấp
- Chấm điểm 4 tiêu chí (1-10):
  1. Plot coherence (mạch truyện liền mạch?)
  2. Character voice (nhân vật có đúng tính cách?)
  3. Prose quality (văn phong, mô tả, đối thoại)
  4. Emotional impact (cảm xúc truyền tải)
- Tổng < 28/40 → auto-rewrite với feedback cụ thể
- Rewrite > 2 lần → flag human review

### 2.2 Checkpoint / Resume
- Mỗi chunk (3 chunks/chương) lưu state riêng
- Nếu crash giữa chunk 2, resume từ chunk 2 thay vì viết lại từ đầu

---

## Phase 3: Prompt Engineering

### 3.1 Prompt Versioning
- Tách toàn bộ prompt ra file YAML
- Version control riêng biệt
- A/B test trên 3 chương trước khi roll out

---

## Phase 4: Observability

### 4.1 Trace Logging
- Mỗi chapter có trace_id
- Theo dõi latency từng agent
- Token cost theo agent

---

## Stack công nghệ 2026

| Component | Công nghệ | Lý do |
|-----------|-----------|-------|
| Vector DB | Qdrant (Docker) | Rust-based, top performance 2026 |
| Embedding | BGE-M3 (Ollama) | Best OSS multilingual, tiếng Việt tốt |
| RAG Framework | Tự build trên Qdrant client | Đơn giản, không cần LangChain |
| Bible Store | JSON + Git-like snapshot | Flat-file vẫn phù hợp |
| Quality Gate | LLM-as-a-Judge | State of the art 2026 |

---

## Tiến độ ước tính
- Phase 1: 1-2 ngày
- Phase 2: 1 ngày
- Phase 3+4: 1-2 ngày
- Tổng: 3-5 ngày trước khi viết tiếp "Bản Trường"
