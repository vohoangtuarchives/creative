#!/bin/bash
# Test webhook without running full pipeline
curl -s -X POST http://localhost:5678/webhook/creative-house-publish \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Bài viết thử nghiệm",
    "excerpt": "Đây là nội dung thử nghiệm webhook.",
    "url": "https://tuzy.vn/bai-viet-thu-nghiem.html",
    "thumbnail_url": "https://tuzy.vn/media/test.jpg",
    "slug": "bai-viet-thu-nghiem",
    "tags": ["test"],
    "word_count": 500,
    "read_time": 3
  }' \
  -w "\nHTTP Status: %{http_code}\n"
