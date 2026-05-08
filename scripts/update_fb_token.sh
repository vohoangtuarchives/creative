#!/bin/bash
# Update Facebook Page Access Token for n8n workflow
# Usage: ./update_fb_token.sh "EAABwC..."

TOKEN="$1"
if [ -z "$TOKEN" ]; then
    echo "Usage: $0 <FACEBOOK_PAGE_ACCESS_TOKEN>"
    echo "Example: $0 EAABwCZ..."
    exit 1
fi

DB="/var/lib/docker/volumes/creative-house_n8n_data/_data/database.sqlite"
python3 << PYEOF
import sqlite3, json, re

db = "$DB"
conn = sqlite3.connect(db)
c = conn.cursor()

# Find the Facebook workflow
c.execute("SELECT id, nodes FROM workflow_entity WHERE name = 'Creative House → Facebook'")
row = c.fetchone()
if not row:
    print("Workflow not found!")
    exit(1)

wf_id, nodes_json = row
nodes = json.loads(nodes_json)

updated = False
for node in nodes:
    if node["name"] == "Post to Facebook":
        old_url = node["parameters"]["url"]
        new_url = re.sub(r'access_token=[^&]+', 'access_token=$TOKEN', old_url)
        node["parameters"]["url"] = new_url
        updated = True
        print(f"Updated token in node '{node['name']}'")

if updated:
    c.execute("UPDATE workflow_entity SET nodes = ? WHERE id = ?", (json.dumps(nodes, ensure_ascii=False), wf_id))
    conn.commit()
    print("Workflow updated in database.")
else:
    print("Facebook node not found.")

conn.close()
PYEOF

# Publish and restart n8n
docker exec creative-house-n8n n8n publish:workflow --id a38da2a3-da7a-4d4c-ba85-3dc97313925f
docker restart creative-house-n8n
sleep 10

echo "✅ Facebook token updated. n8n restarted and workflow active."
