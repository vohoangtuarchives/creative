"""
Monetization Engine - Economic Autonomy for Creative House.
Tracks traffic, estimates revenue, inserts affiliate links, optimizes monetization strategy.
"""
import os
import sys
import json
import re
import sqlite3
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional
from collections import Counter

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import BASE_DIR, CONTENT_DIR

DB_PATH = BASE_DIR / "data" / "monetization.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Affiliate programs (placeholder configs)
AFFILIATE_PROGRAMS = {
    "shopee": {
        "name": "Shopee Affiliate",
        "enabled": False,
        "base_url": "https://shopee.vn",
        "commission_rate": 0.05,  # 5%
        "cookie_duration_days": 30,
    },
    "lazada": {
        "name": "Lazada Affiliate",
        "enabled": False,
        "base_url": "https://lazada.vn",
        "commission_rate": 0.04,
        "cookie_duration_days": 30,
    },
    "tiki": {
        "name": "Tiki Affiliate",
        "enabled": False,
        "base_url": "https://tiki.vn",
        "commission_rate": 0.03,
        "cookie_duration_days": 30,
    },
    "amazon": {
        "name": "Amazon Associates",
        "enabled": False,
        "base_url": "https://amazon.com",
        "commission_rate": 0.04,
        "cookie_duration_days": 24,
    },
}

# RPM estimates by niche (Vietnamese market, USD)
NICHE_RPM = {
    "Công nghệ": 2.5,
    "Tâm lý": 3.0,
    "Khởi nghiệp": 4.0,
    "Du lịch": 2.0,
    "Lifestyle": 2.5,
    "Sức khỏe": 3.5,
    "Lịch sử": 1.5,
    "Văn hóa": 1.5,
    "default": 2.0,
}

# Keywords that trigger affiliate link insertion
AFFILIATE_KEYWORDS = {
    "sách": "shopee",
    "laptop": "shopee",
    "điện thoại": "shopee",
    "khóa học": "shopee",
    "tool": "shopee",
    "app": "shopee",
    "phần mềm": "shopee",
    "travel gear": "lazada",
    "balo": "lazada",
    "máy ảnh": "tiki",
}


class MonetizationDB:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS traffic_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT UNIQUE NOT NULL,
                    pageviews INTEGER DEFAULT 0,
                    unique_visitors INTEGER DEFAULT 0,
                    top_articles TEXT,  -- JSON
                    source TEXT DEFAULT 'nginx',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS revenue_estimates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    pageviews INTEGER,
                    rpm REAL,
                    estimated_revenue REAL,
                    source TEXT,  -- adsense, affiliate, combined
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS affiliate_links (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    article_slug TEXT,
                    keyword TEXT,
                    original_text TEXT,
                    affiliate_url TEXT,
                    program TEXT,
                    clicks INTEGER DEFAULT 0,
                    conversions INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS monetization_decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    decision TEXT,
                    reason TEXT,
                    estimated_impact REAL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
            """)

    def save_traffic(self, date: str, pageviews: int, unique_visitors: int,
                     top_articles: dict = None):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO traffic_stats
                   (date, pageviews, unique_visitors, top_articles)
                   VALUES (?, ?, ?, ?)""",
                (date, pageviews, unique_visitors,
                 json.dumps(top_articles) if top_articles else None)
            )
            conn.commit()

    def save_revenue(self, date: str, pageviews: int, rpm: float,
                     estimated_revenue: float, source: str = "combined"):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO revenue_estimates (date, pageviews, rpm, estimated_revenue, source)
                   VALUES (?, ?, ?, ?, ?)""",
                (date, pageviews, rpm, estimated_revenue, source)
            )
            conn.commit()

    def get_traffic_history(self, days: int = 30) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """SELECT * FROM traffic_stats
                   WHERE date > date('now', '-' || ? || ' days')
                   ORDER BY date DESC""",
                (days,)
            ).fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(traffic_stats)").fetchall()]
            return [dict(zip(cols, row)) for row in rows]

    def get_revenue_history(self, days: int = 30) -> List[dict]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """SELECT * FROM revenue_estimates
                   WHERE date > date('now', '-' || ? || ' days')
                   ORDER BY date DESC""",
                (days,)
            ).fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(revenue_estimates)").fetchall()]
            return [dict(zip(cols, row)) for row in rows]

    def log_decision(self, decision: str, reason: str, impact: float = 0):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO monetization_decisions (decision, reason, estimated_impact)
                   VALUES (?, ?, ?)""",
                (decision, reason, impact)
            )
            conn.commit()


class TrafficAnalyzer:
    """Analyzes traffic from nginx logs."""

    def __init__(self):
        self.db = MonetizationDB()
        self.log_file = Path("/var/log/nginx/access.log")

    def analyze_today(self) -> dict:
        """Parse nginx access log for today's traffic."""
        if not self.log_file.exists():
            return {"pageviews": 0, "unique_visitors": 0, "top_articles": {}}

        today = datetime.now().strftime("%d/%b/%Y")
        pageviews = 0
        visitors = set()
        article_hits = Counter()

        try:
            # Use awk for efficiency on large logs
            result = subprocess.run(
                ["awk", f"/\\[{today}/ {{print $1, $7}}", str(self.log_file)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            for line in result.stdout.strip().split("\n"):
                if not line.strip():
                    continue
                parts = line.split()
                if len(parts) >= 2:
                    ip = parts[0]
                    path = parts[1]
                    pageviews += 1
                    visitors.add(ip)
                    # Track article views
                    if path.endswith(".html") and not path.startswith("/static"):
                        slug = path.strip("/").replace(".html", "")
                        article_hits[slug] += 1
        except Exception as e:
            print(f"Traffic analysis error: {e}")
            return {"pageviews": 0, "unique_visitors": 0, "top_articles": {}, "error": str(e)}

        top_articles = dict(article_hits.most_common(10))
        return {
            "pageviews": pageviews,
            "unique_visitors": len(visitors),
            "top_articles": top_articles,
        }

    def estimate_revenue(self, pageviews: int, niche: str = "default") -> dict:
        """Estimate daily revenue based on pageviews and niche RPM."""
        rpm = NICHE_RPM.get(niche, NICHE_RPM["default"])
        # Affiliate revenue estimate (conservative: 10% of ad revenue)
        ad_revenue = (pageviews / 1000) * rpm
        affiliate_revenue = ad_revenue * 0.1
        total = ad_revenue + affiliate_revenue

        return {
            "pageviews": pageviews,
            "rpm": rpm,
            "ad_revenue": round(ad_revenue, 2),
            "affiliate_revenue": round(affiliate_revenue, 2),
            "total_revenue": round(total, 2),
        }


class AffiliateEngine:
    """Manages affiliate link insertion and tracking."""

    def __init__(self):
        self.db = MonetizationDB()
        self.programs = AFFILIATE_PROGRAMS

    def find_insertion_points(self, content: str) -> List[dict]:
        """Find keywords in content that could have affiliate links."""
        points = []
        for keyword, program in AFFILIATE_KEYWORDS.items():
            if not self.programs.get(program, {}).get("enabled", False):
                continue
            for match in re.finditer(r'\b' + re.escape(keyword) + r'\b', content, re.IGNORECASE):
                # Check if already a link
                context_start = max(0, match.start() - 50)
                context_end = min(len(content), match.end() + 50)
                context = content[context_start:context_end]
                if '<a ' in context or '[link' in context:
                    continue
                points.append({
                    "keyword": keyword,
                    "program": program,
                    "position": match.start(),
                    "context": context,
                })
        return points

    def insert_affiliate_links(self, article: dict) -> dict:
        """Insert affiliate links into article content."""
        content = article.get("content", "")
        slug = article.get("slug", "")
        points = self.find_insertion_points(content)

        if not points:
            return article

        # Insert links (max 3 per article)
        modified = content
        offset = 0
        for point in points[:3]:
            keyword = point["keyword"]
            program = point["program"]
            # Build affiliate URL (placeholder)
            aff_url = self._build_affiliate_url(keyword, program)
            if not aff_url:
                continue

            pos = point["position"] + offset
            link_html = f'<a href="{aff_url}" target="_blank" rel="nofollow sponsored">{keyword}</a>'
            modified = modified[:pos] + link_html + modified[pos + len(keyword):]
            offset += len(link_html) - len(keyword)

            # Log
            with sqlite3.connect(self.db.db_path) as conn:
                conn.execute(
                    """INSERT INTO affiliate_links (article_slug, keyword, original_text, affiliate_url, program)
                       VALUES (?, ?, ?, ?, ?)""",
                    (slug, keyword, point["context"], aff_url, program)
                )
                conn.commit()

        article["content"] = modified
        article["affiliate_links_inserted"] = len(points[:3])
        return article

    def _build_affiliate_url(self, keyword: str, program: str) -> Optional[str]:
        """Build affiliate URL. Requires actual affiliate API keys."""
        pid = self.programs.get(program, {})
        if not pid.get("enabled", False):
            return None
        # Placeholder - in production, use actual affiliate API
        base = pid.get("base_url", "")
        # Mock tracking parameter
        return f"{base}/search?q={keyword}&aff_id=DEMO123"

    def get_best_performing_keywords(self, limit: int = 10) -> List[dict]:
        """Get keywords with highest click-through."""
        with sqlite3.connect(self.db.db_path) as conn:
            rows = conn.execute(
                """SELECT keyword, program, SUM(clicks) as total_clicks,
                   SUM(conversions) as total_conversions
                   FROM affiliate_links
                   GROUP BY keyword, program
                   ORDER BY total_clicks DESC
                   LIMIT ?""",
                (limit,)
            ).fetchall()
            return [
                {"keyword": r[0], "program": r[1], "clicks": r[2], "conversions": r[3]}
                for r in rows
            ]


class MonetizationAgent:
    """Main monetization agent that runs daily."""

    def __init__(self):
        self.db = MonetizationDB()
        self.traffic = TrafficAnalyzer()
        self.affiliate = AffiliateEngine()

    def run_daily(self) -> dict:
        """Run full monetization cycle."""
        today = datetime.now().strftime("%Y-%m-%d")

        # 1. Analyze traffic
        traffic_data = self.traffic.analyze_today()
        self.db.save_traffic(
            today,
            traffic_data["pageviews"],
            traffic_data["unique_visitors"],
            traffic_data.get("top_articles")
        )

        # 2. Estimate revenue
        pv = traffic_data["pageviews"]
        revenue = self.traffic.estimate_revenue(pv)
        self.db.save_revenue(today, pv, revenue["rpm"], revenue["total_revenue"])

        # 3. Make decisions
        decisions = []
        if pv < 100:
            decisions.append({
                "decision": "Focus on SEO and content quality",
                "reason": f"Low traffic ({pv} PV). Need organic growth before monetization.",
                "impact": 0,
            })
        elif 100 <= pv < 1000:
            decisions.append({
                "decision": "Enable affiliate links for high-intent keywords",
                "reason": f"Moderate traffic ({pv} PV). Start light monetization.",
                "impact": revenue["affiliate_revenue"],
            })
        else:
            decisions.append({
                "decision": "Full monetization: affiliate + ad placement optimization",
                "reason": f"Good traffic ({pv} PV). Maximize revenue per visitor.",
                "impact": revenue["total_revenue"],
            })

        for d in decisions:
            self.db.log_decision(d["decision"], d["reason"], d["impact"])

        return {
            "date": today,
            "traffic": traffic_data,
            "revenue": revenue,
            "decisions": decisions,
        }

    def get_dashboard(self) -> dict:
        """Get monetization dashboard data."""
        traffic = self.db.get_traffic_history(30)
        revenue = self.db.get_revenue_history(30)

        total_pv = sum(t["pageviews"] or 0 for t in traffic)
        total_rev = sum(r["estimated_revenue"] or 0 for r in revenue)
        avg_rpm = (total_rev / total_pv * 1000) if total_pv > 0 else 0

        return {
            "summary": {
                "total_pageviews_30d": total_pv,
                "total_revenue_30d": round(total_rev, 2),
                "avg_rpm": round(avg_rpm, 2),
                "traffic_trend": "up" if len(traffic) >= 2 and traffic[0]["pageviews"] > traffic[-1]["pageviews"] else "stable",
            },
            "traffic_history": traffic[:7],
            "revenue_history": revenue[:7],
            "top_keywords": self.affiliate.get_best_performing_keywords(5),
        }


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "daily"

    agent = MonetizationAgent()

    if cmd == "daily":
        result = agent.run_daily()
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))

    elif cmd == "dashboard":
        dash = agent.get_dashboard()
        print(json.dumps(dash, indent=2, ensure_ascii=False, default=str))

    elif cmd == "insert":
        slug = sys.argv[2] if len(sys.argv) > 2 else None
        if slug:
            filepath = CONTENT_DIR / f"{slug}.json"
            if filepath.exists():
                with open(filepath) as f:
                    article = json.load(f)
                result = agent.affiliate.insert_affiliate_links(article)
                print(f"Inserted {result.get('affiliate_links_inserted', 0)} links")
            else:
                print(f"Article not found: {slug}")
