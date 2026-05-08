#!/usr/bin/env python3
"""
#8 Self-improving, #9 Agent Debate, #12 Predictive Analytics
"""
import json
from datetime import datetime
from pathlib import Path
from config import BASE_DIR, CONTENT_DIR, DATA_DIR, LOGS_DIR, MEDIA_DIR, WEBSITE_DIR, OUTPUT_DIR


class DebateAgent:
    """#9 Two agents debate to pick the best option."""

    def __init__(self, llm_client):
        self.llm = llm_client

    def debate(self, topic: str, options: list[str], context: str = "") -> dict:
        """Run a debate between Pro and Con agents."""
        # ProAgent argues for option 1
        pro_prompt = f"""Bạn là ProAgent. Hãy tranh luận TẠI SAO phương án 1 là tốt nhất.

Chủ đề: {topic}
Phương án 1: {options[0]}
Phương án 2: {options[1] if len(options) > 1 else 'không có'}

Bối cảnh: {context}

Viết 3 lý论点 mạnh mẽ, sắc bén, logic chặt chẽ.
"""
        pro_args = self.llm.generate(pro_prompt, temperature=0.8)

        # ConAgent argues for option 2
        con_prompt = f"""Bạn là ConAgent. Hãy tranh luận TẠI SAO phương án 2 là tốt hơn, HOẶC tại sao phương án 1 có vấn đề.

Chủ đề: {topic}
Phương án 1: {options[0]}
Phương án 2: {options[1] if len(options) > 1 else 'không có'}

Lập luận của ProAgent: {pro_args[:500]}

Viết 3 phản biện mạnh mẽ.
"""
        con_args = self.llm.generate(con_prompt, temperature=0.8)

        # JudgeAgent decides
        judge_prompt = f"""Bạn là JudgeAgent. Hãy phân tích tranh luận và chọn phương án tốt nhất.

Chủ đề: {topic}

Lập luận Pro: {pro_args[:600]}

Phản biện Con: {con_args[:600]}

Trả về JSON: winner (1 hoặc 2), reasoning (100 chữ), confidence (0-1)
"""
        result = self.llm.generate(judge_prompt, temperature=0.3)
        try:
            decision = json.loads(result[result.find('{'):result.rfind('}')+1])
        except Exception:
            decision = {"winner": 1, "reasoning": "Default selection", "confidence": 0.5}

        return {
            "topic": topic,
            "options": options,
            "pro_args": pro_args,
            "con_args": con_args,
            "decision": decision,
            "winner": options[decision.get("winner", 1) - 1] if len(options) >= decision.get("winner", 1) else options[0],
        }


class SelfImprovementAgent:
    """#8 Agents that improve their own prompts based on feedback."""

    def __init__(self, llm_client, memory):
        self.llm = llm_client
        self.memory = memory

    def evaluate_recent_work(self, agent_name: str, recent_outputs: list[dict]) -> dict:
        """Evaluate recent outputs and suggest prompt improvements."""
        if len(recent_outputs) < 3:
            return {"status": "insufficient_data"}

        avg_words = sum(o.get("word_count", 0) for o in recent_outputs) / len(recent_outputs)
        structures = [o.get("structure_score", 0) for o in recent_outputs]

        issues = []
        if avg_words < 1000:
            issues.append("Outputs too short")
        if len(set(structures)) < 2:
            issues.append("Lack of structural variety")

        if not issues:
            return {"status": "good", "avg_words": avg_words}

        # Generate improved prompt
        improvement_prompt = f"""Agent {agent_name} đang gặp vấn đề: {', '.join(issues)}.

Hãy viết một đoạn hướng dẫn bổ sung (50-100 chữ) để thêm vào system prompt của agent này.
Tập trung vào việc khắc phục các vấn đề trên.
"""
        suggestion = self.llm.generate(improvement_prompt, temperature=0.7)

        return {
            "status": "needs_improvement",
            "issues": issues,
            "avg_words": avg_words,
            "suggestion": suggestion,
        }

    def mutate_prompt(self, current_prompt: str, suggestion: str) -> str:
        """Apply suggestion to existing prompt."""
        return f"{current_prompt}\n\n[IMPROVEMENT]: {suggestion}"


class TrendAnalyzer:
    """#12 Predict trending topics from external sources."""

    def __init__(self):
        self.cache_file = BASE_DIR / "trends_cache.json"
        self.cache = json.loads(self.cache_file.read_text()) if self.cache_file.exists() else {}

    def fetch_google_trends(self, keywords: list[str] = None) -> list[str]:
        """Fetch trending searches (placeholder - needs pytrends or scraping)."""
        # Placeholder implementation
        return []

    def analyze_local_content(self) -> list[str]:
        """Find frequently used topics in existing content."""
        from agent_cms import ContentRegistry
        registry = ContentRegistry()
        articles = registry.find(content_type="article", limit=50)

        topics = {}
        for art in articles:
            meta = json.loads(art.get("metadata_json", "{}"))
            for tag in meta.get("tags", []):
                topics[tag] = topics.get(tag, 0) + 1

        return sorted(topics, key=topics.get, reverse=True)[:10]

    def predict_hot_topics(self) -> list[dict]:
        """Predict which topics will be hot."""
        local = self.analyze_local_content()
        return [{"topic": t, "confidence": 0.7, "source": "local_trend"} for t in local[:5]]