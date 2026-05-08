# Narrative Pipeline — Kiến trúc viết truyện chất lượng cao

## Vấn đề hiện tại
- Viết theo chunk → prose đơn điệu, lặp cấu trúc
- Không có planning ở scene level → thiếu dramatic arc trong chương
- Không có style fingerprint → AI tự do drift theo bias của model
- Không có theo dõi emotional journey → cảm xúc flat hoặc lặp

## Kiến trúc mới: 6-layer pipeline

```
Layer 1: ARC PLANNER
    Input: Story bible + current position
    Output: 5-chapter arc plan (narrative goal, emotional arc, character beat)

Layer 2: SCENE BEAT GENERATOR
    Input: Arc plan + chapter position
    Output: 5-7 scene beats (type, chars, sensory, emotion, dramatic function)

Layer 3: STYLE FINGERPRINT
    Input: Best chapters + user preferences
    Output: Style rules (sentence rhythm, metaphor density, dialogue style, pacing)

Layer 4: PROSE WRITER (per scene beat)
    Input: Beat + style rules + anti-repetition context
    Output: Raw prose

Layer 5: DRAMATIC VALIDATOR
    Input: Full chapter
    Output: Structure score + fix suggestions

Layer 6: POLISHER
    Input: Validated chapter
    Output: Final chapter
```

## Style Fingerprint (quyết định chất lượng câu chữ)

```yaml
style:
  sentence_rhythm: "short_long_alternate"  # câu ngắn 3-5 từ xen câu dài 20+
  opening_variety: 10  # 10 template mở đầu, rotate
  metaphor_density: 3  # ít nhất 3 metaphor/simile / 1000 từ
  repetition_window: 200  # không lặp từ trong 200 từ
  dialogue_tags: ["quát", "gằn", "thì thầm", "rít", "thở dài", "cưỡng lại"]
  sensory_rotation: ["thị_giác", "thính_giác", "khứu_giác", "vị_giác", "xúc_giác"]
  show_dont_tell: true
  vietnamese_voice: "raw_chân_thực"  # không hoa mỹ, không từ Hán Việt cao sang
```

## Anti-Repetition Engine

Lưu cache 5 chương gần nhất:
- Opening phrases (first 50 chars)
- Action beats (động từ chính + object)
- Sensory images (hình ảnh đã dùng)
- Dialogue patterns (cấu trúc câu thoại)

Inject vào prompt: "KHÔNG DÙNG: [list các yếu tố đã lặp]"

## Dramatic Structure Validator

Chấm điểm chương theo Freytag's Pyramid:
1. Exposition (10%)
2. Rising Action (30%)
3. Climax (20%)
4. Falling Action (20%)
5. Resolution + Hook (20%)

Score < 7/10 → rewrite beat thiếu sót.
