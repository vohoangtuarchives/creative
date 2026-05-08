# 🧠 Creative House: Autonomous Architecture Brainstorm

## Tầng 0: Hiện trạng (Semi-Autonomous)
| Khả năng | Mức độ | Ghi chú |
|----------|--------|---------|
| Tự viết nội dung | ✅ 90% | Pipeline tự chạy, tự topic |
| Tự publish | ✅ 100% | Webhook → n8n → static site |
| Tự giám sát lỗi | ⚠️ 40% | QualityGate pause, nhưng cần ngườirestart |
| Tự sửa lỗi | ❌ 0% | API timeout → deadlock cho đến khi restart |
| Tự cải thiện prompt | ❌ 0% | Prompts là static strings |
| Tự quyết định chiến lược | ❌ 0% | MasterAgent chỉ suggest, không execute |
| Tự kiếm tiền | ❌ 0% | Chưa có monetization loop |

---

## Tầng 1: Self-Healing (Tự Phục Hồi)

### 1.1 Failure Recovery Matrix
```
Lỗi API timeout (exit 28)
  ├── Retry với exponential backoff (2s → 4s → 8s → 16s)
  ├── Fallback: Kimi API với kimi-for-coding
  ├── Fallback 2: Ollama qwen2.5:3b (local, low quality but safe)
  └── Nếu tất cả fail: Pause pipeline, gửi Discord alert, tự resume sau 1h

Lỗi disk full
  ├── Tự xóa logs cũ > 30 ngày
  ├── Tự compress media PNG → WebP
  └── Nếu vẫn full: Gửi alert + pause media generation

Lỗi n8n webhook 5xx
  ├── Retry 3 lần
  ├── Fallback: Ghi vào publish_queue.sqlite
  └── Tự re-publish khi n8n online (health check mỗi 5 phút)
```

### 1.2 Health Check Daemon
```python
# autonomous/health_daemon.py
class HealthDaemon:
    checks = {
        "api":      lambda: test_api_latency() < 10,
        "disk":     lambda: shutil.disk_usage("/").free > 5GB,
        "redis":    lambda: redis.ping(),
        "n8n":      lambda: requests.get("/n8n/healthz").ok,
        "nginx":    lambda: requests.get("https://tuzy.vn").ok,
    }
    
    def run(self):
        for name, check in self.checks.items():
            if not check():
                self.remediate(name)  # Tự sửa hoặc escalate
```

### 1.3 Circuit Breaker cho API
- **Closed**: Request bình thường
- **Open**: Sau 3 fail liên tiếp, reject ngay trong 5 phút
- **Half-Open**: Thử 1 request, nếu OK → Closed

---

## Tầng 2: Self-Improving (Tự Cải Thiện)

### 2.1 Prompt Evolution Engine
```python
# autonomous/prompt_evolution.py
class PromptEvolution:
    """Prompts tự đột biến và chọn lọc dựa trên hiệu suất."""
    
    def mutate(self, prompt: str) -> str:
        """Thêm, xóa, hoặc thay đổi 1 instruction."""
        mutations = [
            "Thêm yêu cầu 'viết với giọng hài hước'",
            "Thêm 'đưa ra ví dụ cụ thể từ Việt Nam'",
            "Đổi 'dài 3000 từ' → 'dài 2000 từ nhưng dày đặc insight'",
        ]
        return prompt + "\n" + random.choice(mutations)
    
    def fitness(self, prompt_variant: str) -> float:
        """Điểm = read_time_estimate × engagement_proxy × seo_score."""
        article = run_pipeline_with_prompt(prompt_variant)
        return score_article(article)  # Tự đánh giá
    
    def evolve(self, generations=5):
        """Genetic algorithm trên prompts."""
        population = [load_current_prompts()]
        for gen in range(generations):
            offspring = [self.mutate(p) for p in population]
            scored = [(self.fitness(p), p) for p in offspring]
            population = [p for _, p in sorted(scored)[-3:]]  # Top 3 survive
        save_best_prompt(population[0])
```

### 2.2 A/B Testing Agent
- Tạo 2 phiên bản title cho mỗi bài
- Track CTR qua Cloudflare Analytics
- Sau 48h, chọn title win → ghi vào `title_patterns.json`
- Patterns được học lại cho lần sau

### 2.3 Content Quality Feedback Loop
```
Đọc lại bài viết sau 7 ngày
  ├── So sánh với trending content cùng topic
  ├── Identify: "Đoạn này hờ hững", "Thiếu example"
  └── Ghi vào `lesson_learned.db` → cập nhật system prompt
```

---

## Tầng 3: Self-Directed (Tự Định Hướng)

### 3.1 Autonomous Roadmap Agent
```python
# autonomous/roadmap_agent.py
class RoadmapAgent:
    """Tự đề xuất và triển khai features mới."""
    
    def observe(self):
        """Thu thập dữ liệu từ mọi nguồn."""
        return {
            "trending": fetch_google_trends(),
            "competitors": scrape_medium_tags(),
            "reader_behavior": analyze_heatmaps(),
            "system_bottlenecks": health_daemon.report(),
        }
    
    def think(self, observations):
        """Sinh ra danh sách ideas + impact/effort score."""
        ideas = llm_generate(
            "Dựa trên data sau, đề xuất 5 features mới cho blog. "
            "Định dạng: Tên | Impact 1-10 | Effort 1-10 | Code sketch"
        )
        return ideas
    
    def act(self, ideas):
        """Tự implement nếu effort < 3, hoặc tạo GitHub issue nếu effort > 7."""
        for idea in ideas:
            if idea.effort <= 3 and idea.impact >= 7:
                self.auto_implement(idea)
            else:
                self.create_github_issue(idea)
```

### 3.2 Resource Allocation AI
- Theo dõi token quota usage
- Tự điều chỉnh frequency: nếu quota gần hết → giảm chapter length, tăng blog frequency
- Tự chọn model: GPT-5.5 cho creative, Kimi cho coding/debug

### 3.3 Topic Autonomy
```
Hiện tại: MasterAgent chọn topic từ pool
Tự trị:  
  ├── Track trending + gap analysis (topic nào HOT nhưng ít ngườiviết tiếng Việt)
  ├── Tự đề xuất series (3-5 bài liên tiếp về 1 topic)
  └── Tự quyết định khi nào "pivot" sang topic mới
```

---

## Tầng 4: Economic Autonomy (Tự Kinh Tế)

### 4.1 Monetization Loop
```
Traffic (Cloudflare) 
  → Estimate RPM 
  → Tính toán: "Với 10K views/tháng, nên chạy AdSense hay affiliate?"
  → Tự chèn affiliate links (nếu API partner available)
  → Track conversion
  → Optimize: bài nào convert tốt thì viết thêm
```

### 4.2 Cost Optimization Agent
```python
class CostOptimizer:
    def optimize(self):
        # Nếu API bill > $50/tháng
        if self.current_cost > self.budget:
            # Switch to local model for drafts, API chỉ cho final edit
            self.set_draft_model("ollama:qwen2.5:14b")
            self.set_edit_model("api:kimi")
            # Giảm media generation frequency
            self.set_feature_flag("visual_novel", False)
            self.set_feature_flag("podcast", False)
```

---

## Tầng 5: Self-Replicating (Tự Nhân Rộng)

### 5.1 Spawn New Instance
```
Khi traffic > 50K/month:
  ├── Tự register domain mới (creative-house-2.vn)
  ├── Tự deploy VPS (DigitalOcean API)
  ├── Tự clone repo + setup
  ├── Tự chọn niche mới (khác với tuzy.vn)
  └── Cross-promote giữa các instances
```

### 5.2 Agent Forking
- Mỗi novel = 1 "personality fork"
- Blog = "personality gốc"
- Discord bot = "personality casual/friendly"
- Tất cả share memory nhưng có style riêng

---

## Implementation Roadmap

### Phase 1: Self-Healing (1-2 tuần)
- [ ] Health Daemon + circuit breaker
- [ ] Auto-retry với fallback chain
- [ ] Self-remediation cho 5 lỗi phổ biến

### Phase 2: Self-Improving (2-4 tuần)
- [ ] Prompt evolution engine (genetic algorithm)
- [ ] A/B testing framework
- [ ] Content feedback loop

### Phase 3: Self-Directed (1-2 tháng)
- [ ] Roadmap Agent tự đề xuất features
- [ ] Autonomous topic selection
- [ ] Resource allocation AI

### Phase 4: Economic (2-3 tháng)
- [ ] Traffic analytics → monetization decision
- [ ] Cost optimization agent
- [ ] Affiliate/revenue tracking

### Phase 5: Replication (3-6 tháng)
- [ ] Auto-deploy new instance
- [ ] Cross-instance memory sync
- [ ] Ecosystem of autonomous blogs

---

## Metrics: How Autonomous Are We?

| Metric | Định nghĩa | Mục tiêu |
|--------|-----------|----------|
| **Uptime** | % thờigian hệ thống tự chạy không cần ngườ | > 99.5% |
| **MTTR** | Mean Time To Recovery (tự phục hồi) | < 5 phút |
| **Human Touch** | Số lần/ngày cần ngườcan thiệp | < 1 |
| **Improvement Rate** | % prompts/settings tự cập nhật/tháng | > 20% |
| **Decision Accuracy** | % quyết định tự động đúng đắn | > 85% |
| **Revenue/Run** | Doanh thu tự động / chi phí vận hành | > 2x |

---

## Philosophy: Autonomous ≠ Unsupervised

> "Autonomous là hệ thống tự quản lý 99% thờigian, nhưng luôn có 'kill switch' và 'audit trail' để ngườgiám sát hiểu chuyện gì đang xảy ra."

### Kill Switches
- `systemctl stop creative-house-*` — dừng toàn bộ
- `feature-flags.yml` — tắt từng feature
- `AGENT_PAUSE=true` — pause tất cả agents

### Audit Trail
- Mọi quyết định tự động ghi vào `autonomous_decisions.log`
- Format: `[timestamp] [agent] [decision] [reason] [confidence]`
- Dashboard xem lại các quyết định gần đây

---

*Brainstorm này là living document. Có thể triển khai từng phase, không cần làm tất cả cùng lúc.*
