import json
from pathlib import Path
from config import CONTENT_DIR, SITE_URL


def build_search_index():
    """Build a client-side search index from all articles."""
    articles = []
    for filepath in sorted(CONTENT_DIR.glob("*.json")):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                article = json.load(f)
            articles.append({
                "title": article.get("title", ""),
                "slug": article.get("slug", ""),
                "excerpt": article.get("excerpt", ""),
                "topic": article.get("topic", ""),
                "tags": article.get("tags", []),
                "content": article.get("content", "")[:500],  # First 500 chars for search
            })
        except Exception:
            pass

    index = {
        "site_url": SITE_URL,
        "articles": articles,
    }

    output = Path("/var/www/creative-house/static/js/search-index.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False)

    return len(articles)


if __name__ == "__main__":
    count = build_search_index()
    print(f"Search index built with {count} articles.")
