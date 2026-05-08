"""
Self-Replication Engine - Spawns new autonomous blog instances.
"""
import os
import sys
import json
import random
import string
import sqlite3
import subprocess
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import BASE_DIR

DB_PATH = BASE_DIR / "data" / "replication.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Niche templates for new instances
NICHE_TEMPLATES = [
    {"name": "TechViet", "niche": "Công nghệ Việt Nam", "topics": ["AI", "Blockchain", "Startup VN", "Gadget reviews"]},
    {"name": "SốngXanh", "niche": "Lifestyle bền vững", "topics": ["Zero waste", "Thực dưỡng", "Du lịch xanh", "Minimalism"]},
    {"name": "TâmLýPlus", "niche": "Tâm lý học ứng dụng", "topics": ["Tự tin", "Quản lý stress", "EQ", "Tâm lý tích cực"]},
    {"name": "LịchSửVN", "niche": "Lịch sử Việt Nam", "topics": ["Triều đại", "Anh hùng", "Văn hóa cổ", "Di tích"]},
    {"name": "CryptoVN", "niche": "Crypto & DeFi", "topics": ["Bitcoin", "Ethereum", "DeFi", "NFT"]},
    {"name": "SứcKhỏe365", "niche": "Sức khỏe toàn diện", "topics": ["Dinh dưỡng", "Tập luyện", "Ngủ ngon", "Thiền"]},
]


class ReplicationDB:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS instances (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    domain TEXT UNIQUE,
                    niche TEXT,
                    status TEXT DEFAULT 'provisioning',  -- provisioning, active, paused, retired
                    server_ip TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    last_sync TEXT,
                    traffic_pageviews INTEGER DEFAULT 0,
                    revenue_estimate REAL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS sync_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    instance_id INTEGER,
                    sync_type TEXT,  -- memory, content, config
                    status TEXT,
                    details TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
            """)

    def register_instance(self, name: str, domain: str, niche: str) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                """INSERT INTO instances (name, domain, niche)
                   VALUES (?, ?, ?)""",
                (name, domain, niche)
            )
            conn.commit()
            return cur.lastrowid

    def update_instance(self, instance_id: int, **kwargs):
        with sqlite3.connect(self.db_path) as conn:
            for key, val in kwargs.items():
                conn.execute(
                    f"UPDATE instances SET {key} = ? WHERE id = ?",
                    (val, instance_id)
                )
            conn.commit()

    def get_instances(self, status: str = None) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM instances WHERE status = ? ORDER BY created_at DESC",
                    (status,)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM instances ORDER BY created_at DESC"
                ).fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(instances)").fetchall()]
            return [dict(zip(cols, row)) for row in rows]

    def log_sync(self, instance_id: int, sync_type: str, status: str, details: str = None):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO sync_log (instance_id, sync_type, status, details)
                   VALUES (?, ?, ?, ?)""",
                (instance_id, sync_type, status, details)
            )
            conn.commit()


class ReplicationEngine:
    """Manages spawning and orchestrating new instances."""

    def __init__(self):
        self.db = ReplicationDB()

    def should_spawn(self, current_traffic: int = None) -> bool:
        """Decide if we should spawn a new instance."""
        instances = self.db.get_instances(status="active")
        if len(instances) >= 5:
            return False  # Max 5 instances for now

        # Spawn when traffic > threshold
        if current_traffic and current_traffic > 50000:
            return True

        # Or spawn if we have fewer than 2 instances and system is healthy
        if len(instances) < 2:
            return True

        return False

    def generate_instance_config(self) -> dict:
        """Generate configuration for a new instance."""
        template = random.choice(NICHE_TEMPLATES)
        name = template["name"]
        # Ensure uniqueness
        existing = self.db.get_instances()
        existing_names = {i["name"] for i in existing}
        if name in existing_names:
            suffix = ''.join(random.choices(string.ascii_lowercase, k=3))
            name = f"{name}_{suffix}"

        domain = f"{name.lower().replace('_', '-')}.vn"

        return {
            "name": name,
            "domain": domain,
            "niche": template["niche"],
            "topics": template["topics"],
            "site_name": name,
            "site_tagline": f"Blog {template['niche']} tự động - 24/7",
            "language": "vi",
        }

    def spawn_local_instance(self, config: dict = None) -> dict:
        """
        Spawn a new instance on the same server (subdirectory mode).
        This is a lightweight alternative to full VPS deployment.
        """
        config = config or self.generate_instance_config()
        name = config["name"]
        domain = config["domain"]

        # Create instance directory
        instance_dir = Path(f"/var/www/instances/{name}")
        instance_dir.mkdir(parents=True, exist_ok=True)

        # Clone current site structure
        source = Path("/var/www/creative-house")
        if source.exists():
            import shutil
            for item in source.iterdir():
                if item.is_dir():
                    shutil.copytree(item, instance_dir / item.name, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, instance_dir / item.name)

        # Create instance-specific config
        instance_config = {
            **config,
            "parent_instance": "tuzy.vn",
            "created_at": datetime.now().isoformat(),
        }
        (instance_dir / "instance.json").write_text(
            json.dumps(instance_config, ensure_ascii=False, indent=2)
        )

        # Create nginx config for subdomain (inline in main server block)
        nginx_conf = f"""# Instance: {name}
# This is included in the main server block
# location /instances/{name}/ {{
#     alias {instance_dir}/;
#     index index.html;
#     try_files $uri $uri/ =404;
# }}
"""
        nginx_file = Path(f"/etc/nginx/conf.d/instance_{name}.conf")
        nginx_file.write_text(nginx_conf)

        # Add location to main nginx site config
        main_conf = Path("/etc/nginx/sites-enabled/creative-house")
        if main_conf.exists():
            content = main_conf.read_text()
            location_block = f"""
    location /instances/{name}/ {{
        alias {instance_dir}/;
        index index.html;
        try_files $uri $uri/ =404;
    }}
"""
            # Insert before the last closing brace of the first server block
            if f"/instances/{name}/" not in content:
                # Find the first server block's closing brace
                content = content.replace(
                    "    error_page 404 /404.html;",
                    f"    error_page 404 /404.html;{location_block}"
                )
                main_conf.write_text(content)

        # Register
        instance_id = self.db.register_instance(name, domain, config["niche"])
        self.db.update_instance(instance_id, status="active")

        return {
            "instance_id": instance_id,
            "name": name,
            "domain": domain,
            "path": str(instance_dir),
            "nginx_conf": str(nginx_file),
        }

    def sync_to_instance(self, instance_id: int) -> dict:
        """Sync shared memory and learnings to an instance."""
        instance = self.db.get_instances()
        target = next((i for i in instance if i["id"] == instance_id), None)
        if not target:
            return {"error": "Instance not found"}

        # Sync: lessons learned from feedback loop
        try:
            from autonomous.feedback_loop import FeedbackLoopDB
            fldb = FeedbackLoopDB()
            lessons = fldb.get_lessons(min_frequency=2, limit=20)
            sync_data = {
                "lessons": lessons,
                "synced_at": datetime.now().isoformat(),
            }
            instance_dir = Path(f"/var/www/instances/{target['name']}")
            if instance_dir.exists():
                (instance_dir / "shared_memory.json").write_text(
                    json.dumps(sync_data, ensure_ascii=False, indent=2)
                )
            self.db.log_sync(instance_id, "memory", "success", f"Synced {len(lessons)} lessons")
            return {"status": "success", "lessons_synced": len(lessons)}
        except Exception as e:
            self.db.log_sync(instance_id, "memory", "error", str(e))
            return {"status": "error", "error": str(e)}

    def spawn_vps_instance(self, config: dict = None) -> dict:
        """
        Spawn a new instance on a separate VPS.
        Requires cloud provider API keys (DigitalOcean, AWS, etc.).
        This is a placeholder for future implementation.
        """
        config = config or self.generate_instance_config()
        # Placeholder: would use cloud provider API
        return {
            "status": "placeholder",
            "message": "VPS spawning requires cloud provider API integration",
            "config": config,
        }

    def get_ecosystem_report(self) -> dict:
        """Get report on all instances in the ecosystem."""
        instances = self.db.get_instances()
        active = [i for i in instances if i["status"] == "active"]
        return {
            "total_instances": len(instances),
            "active_instances": len(active),
            "instances": instances,
            "total_traffic": sum(i["traffic_pageviews"] or 0 for i in instances),
            "total_revenue": sum(i["revenue_estimate"] or 0 for i in instances),
        }

    def run_cycle(self) -> dict:
        """Run replication cycle: check conditions, spawn if needed."""
        # Check current traffic
        try:
            from autonomous.monetization import TrafficAnalyzer
            traffic = TrafficAnalyzer().analyze_today()
            current_pv = traffic["pageviews"]
        except Exception:
            current_pv = 0

        if self.should_spawn(current_pv):
            config = self.generate_instance_config()
            result = self.spawn_local_instance(config)
            return {
                "action": "spawned",
                "reason": f"Traffic {current_pv} triggered spawn threshold",
                "instance": result,
            }

        return {
            "action": "none",
            "reason": f"Traffic {current_pv} below threshold or max instances reached",
            "ecosystem": self.get_ecosystem_report(),
        }


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"

    engine = ReplicationEngine()

    if cmd == "status":
        report = engine.get_ecosystem_report()
        print(json.dumps(report, indent=2, ensure_ascii=False, default=str))

    elif cmd == "spawn":
        result = engine.spawn_local_instance()
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))

    elif cmd == "cycle":
        result = engine.run_cycle()
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))

    elif cmd == "sync":
        instance_id = int(sys.argv[2]) if len(sys.argv) > 2 else 1
        result = engine.sync_to_instance(instance_id)
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
