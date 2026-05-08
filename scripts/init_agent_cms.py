#!/usr/bin/env python3
"""
Initialize Agent CMS - Sync content, register agents, check system health.
Run this once after deployment or when adding new agents.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "orchestrator"))

from agent_cms import AgentOrchestrator, AgentCapability, PipelineMonitor


def main():
    print("🧠 Initializing Agent Content Orchestration System...")

    orch = AgentOrchestrator()
    monitor = PipelineMonitor()

    # Step 1: Sync existing content from filesystem
    print("\n📂 Syncing content from filesystem...")
    registered = orch.registry.sync_from_filesystem()
    print(f"   Registered {registered} new content items")

    # Step 2: Register all agents
    print("\n🤖 Registering agents...")
    agents = [
        AgentCapability("TopicAgent", can_write=True, content_types=["topic"], pipelines=["blog"]),
        AgentCapability("WriterAgent", can_write=True, content_types=["article"], pipelines=["blog"]),
        AgentCapability("EditorAgent", can_edit=True, content_types=["article"], pipelines=["blog"]),
        AgentCapability("MediaAgent", can_write=True, content_types=["media"], pipelines=["blog"]),
        AgentCapability("PublisherAgent", can_publish=True, content_types=["article"], pipelines=["blog"]),
        AgentCapability("WorldAgent", can_write=True, content_types=["world"], pipelines=["novel"]),
        AgentCapability("CharacterAgent", can_write=True, content_types=["character"], pipelines=["novel"]),
        AgentCapability("PlotAgent", can_write=True, content_types=["plot"], pipelines=["novel"]),
        AgentCapability("ChapterWriterAgent", can_write=True, content_types=["novel_chapter"], pipelines=["novel"]),
        AgentCapability("NovelEditorAgent", can_edit=True, content_types=["novel_chapter"], pipelines=["novel"]),
    ]
    for agent in agents:
        orch.register_agent(agent)
        print(f"   ✅ {agent.name}")

    # Step 3: Initialize pipeline states
    print("\n📊 Initializing pipeline states...")
    orch.memory.set_pipeline_state("blog", {
        "status": "idle",
        "last_run": None,
        "last_success": None,
        "error_count": 0,
        "content_produced": 0,
    })
    orch.memory.set_pipeline_state("novel", {
        "status": "idle",
        "last_run": None,
        "last_success": None,
        "error_count": 0,
        "content_produced": 0,
    })
    print("   ✅ Blog pipeline: idle")
    print("   ✅ Novel pipeline: idle")

    # Step 4: Health report
    print("\n🏥 System Health Report:")
    health = orch.health_report()
    stats = health["content_stats"]
    print(f"   Articles: {stats['published_articles']}/{stats['total_articles']} published")
    print(f"   Chapters: {stats['published_chapters']}/{stats['total_chapters']} published")

    quotas = monitor.get_all_quotas()
    for q in quotas:
        print(f"   Quota {q['provider']}: {q['calls']} calls, {q['tokens']} tokens ({q['status']})")

    conflicts = health["conflicts"]
    if conflicts:
        print(f"   ⚠️  Conflicts detected: {len(conflicts)}")
        for c in conflicts:
            print(f"      - {c['type']} ({c['severity']})")
    else:
        print("   ✅ No conflicts")

    print("\n🎉 Agent CMS initialized successfully!")
    print("\nTo view dashboard:")
    print("   python -c \"from agent_cms import PipelineMonitor; print(PipelineMonitor().dashboard())\"")


if __name__ == "__main__":
    main()
