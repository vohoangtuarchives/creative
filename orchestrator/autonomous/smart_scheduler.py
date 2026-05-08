#!/usr/bin/env python3
"""
Smart Scheduler — Adjusts posting frequency based on:
- API health (slow down if errors)
- Content backlog (speed up if queue is empty)
- Time of day (post during peak hours)
"""
import json
import time
from datetime import datetime, timedelta
from pathlib import Path

from config import LOGS_DIR

_SCHEDULE_STATE = LOGS_DIR / "scheduler_state.json"

# Peak hours for Vietnam audience (UTC+7)
_PEAK_HOURS = {6, 7, 11, 12, 18, 19, 20, 21}

class SmartScheduler:
    def __init__(self):
        self.state = self._load_state()

    def _load_state(self):
        if _SCHEDULE_STATE.exists():
            with open(_SCHEDULE_STATE) as f:
                return json.load(f)
        return {"last_run": 0, "consecutive_errors": 0, "posts_today": 0, "last_day": ""}

    def _save_state(self):
        with open(_SCHEDULE_STATE, "w") as f:
            json.dump(self.state, f)

    def should_run(self, pipeline: str = "blog") -> bool:
        """Decide if pipeline should run now."""
        now = datetime.now()
        now_ts = time.time()

        # Reset daily counter
        today_str = now.strftime("%Y-%m-%d")
        if self.state.get("last_day") != today_str:
            self.state["posts_today"] = 0
            self.state["last_day"] = today_str

        # Check API cooldown from token tracker
        try:
            from autonomous.token_tracker import TokenTracker
            tt = TokenTracker()
            health = tt.health_check()
            if not health["healthy"]:
                print(f"[SCHEDULER] API cost alert — skipping {pipeline}")
                return False
        except Exception:
            pass

        # Peak hour boost: more likely to run during peak
        # datetime.now() returns local system time; assume server is set to UTC+7
        hour = now.hour
        is_peak = hour in _PEAK_HOURS

        # Base interval: 4h normally, 2h during peak if healthy
        base_interval = 4 * 3600
        if is_peak and self.state["consecutive_errors"] == 0:
            base_interval = 2 * 3600

        # Slow down if errors
        if self.state["consecutive_errors"] >= 2:
            base_interval *= 2
            print(f"[SCHEDULER] Slow mode: errors={self.state['consecutive_errors']}")

        last_run = self.state.get(f"last_run_{pipeline}", 0)
        if now_ts - last_run < base_interval:
            return False

        # Max 8 posts/day
        if self.state["posts_today"] >= 8:
            print("[SCHEDULER] Daily post limit reached")
            return False

        self.state[f"last_run_{pipeline}"] = now_ts
        self.state["posts_today"] += 1
        self.state["consecutive_errors"] = max(0, self.state["consecutive_errors"] - 1)
        self._save_state()
        return True

    def record_error(self):
        self.state["consecutive_errors"] = self.state.get("consecutive_errors", 0) + 1
        self._save_state()

    def record_success(self):
        self.state["consecutive_errors"] = max(0, self.state.get("consecutive_errors", 0) - 1)
        self._save_state()


if __name__ == "__main__":
    s = SmartScheduler()
    print(f"Should run blog: {s.should_run('blog')}")
    print(f"State: {s.state}")
