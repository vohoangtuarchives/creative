#!/usr/bin/env python3
"""
MasterAgent entry point - Generates daily plan for all agents.
Run once daily before other pipelines start.
"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "orchestrator"))

from agent_cms.master_agent import MasterAgent


def main():
    print("🧠 MasterAgent generating daily plan...")
    master = MasterAgent()
    plan = master.run()

    print(f"\n📅 Date: {plan['date']}")
    print(f"   Status: {plan['status']}")
    print(f"   Tasks: {plan['total_tasks']}")
    print(f"   Estimated tokens: {plan.get('estimated_tokens', 0):,}")
    print(f"   Available tokens: {plan.get('available_tokens', 0):,}")

    if plan['status'] == 'active':
        print(f"\n📋 Today's tasks:")
        for i, task in enumerate(plan['tasks'], 1):
            print(f"   {i}. [{task['pipeline']}] {task['type']} (priority: {task['priority']})")
    else:
        print(f"\n⚠️  Paused: {plan['reason']}")

    print(f"\n💾 Plan published to shared memory")


if __name__ == "__main__":
    main()
