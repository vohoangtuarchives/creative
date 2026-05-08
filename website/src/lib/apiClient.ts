/**
 * API Client for Creative House backend
 */

const API_BASE = "http://localhost:8001";

function getReaderId(): string {
  let id = localStorage.getItem("ch-reader-id");
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem("ch-reader-id", id);
  }
  return id;
}

async function api(path: string, options: RequestInit = {}) {
  const url = `${API_BASE}${path}`;
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    "X-Reader-ID": getReaderId(),
    ...(options.headers as Record<string, string>),
  };
  const res = await fetch(url, { ...options, headers });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API error ${res.status}: ${text}`);
  }
  return res.json();
}

export function trackReadingProgress(novelSlug: string, chapterNumber: number) {
  return api("/api/reading-progress", {
    method: "POST",
    body: JSON.stringify({ novel_slug: novelSlug, chapter_number: chapterNumber }),
  });
}

export function getReadingProgress(novelSlug: string) {
  return api(`/api/reading-progress/${novelSlug}`);
}

export function createComment(
  novelSlug: string,
  chapterNumber: number,
  paragraphIndex: number,
  text: string
) {
  return api("/api/comments", {
    method: "POST",
    body: JSON.stringify({ novel_slug: novelSlug, chapter_number: chapterNumber, paragraph_index: paragraphIndex, text }),
  });
}

export function getComments(novelSlug: string, chapterNumber: number) {
  return api(`/api/comments?novel_slug=${novelSlug}&chapter_number=${chapterNumber}`);
}

export function toggleReaction(
  novelSlug: string,
  chapterNumber: number,
  paragraphIndex: number,
  emoji: string
) {
  return api("/api/reactions", {
    method: "POST",
    body: JSON.stringify({ novel_slug: novelSlug, chapter_number: chapterNumber, paragraph_index: paragraphIndex, emoji }),
  });
}

export function getReactions(novelSlug: string, chapterNumber: number) {
  return api(`/api/reactions?novel_slug=${novelSlug}&chapter_number=${chapterNumber}`);
}

export function addBookmark(novelSlug: string, status: string = "reading") {
  return api("/api/bookmarks", {
    method: "POST",
    body: JSON.stringify({ novel_slug: novelSlug, status }),
  });
}

export function removeBookmark(novelSlug: string) {
  return api(`/api/bookmarks/${novelSlug}`, { method: "DELETE" });
}

export function getBookmarks() {
  return api("/api/bookmarks");
}

export function getNotifications(limit: number = 50) {
  return api(`/api/notifications?limit=${limit}`);
}

export function markNotificationRead(notificationId: string) {
  return api(`/api/notifications/${notificationId}/read`, { method: "POST" });
}

export function searchNovels(query: string, limit: number = 20) {
  return api(`/api/search?q=${encodeURIComponent(query)}&limit=${limit}`);
}

export function getChapterSummary(novelSlug: string, chapterNumber: number) {
  return api(`/api/ai/chapter-summary?novel_slug=${novelSlug}&chapter_number=${chapterNumber}`);
}

export function getCharacterRecap(novelSlug: string, characterName: string) {
  return api(`/api/ai/character-recap?novel_slug=${novelSlug}&character_name=${encodeURIComponent(characterName)}`);
}

export function getReaderHistory(limit: number = 100) {
  return api(`/api/reader/history?limit=${limit}`);
}

export function getRankings() {
  return api("/api/rankings");
}

export function getDailyReads(days: number = 7) {
  return api(`/api/analytics/reads?days=${days}`);
}

export function updateReaderPreferences(preferences: Record<string, any>) {
  return api("/api/reader/preferences", {
    method: "POST",
    body: JSON.stringify({ preferences }),
  });
}

export function getReaderPreferences() {
  return api("/api/reader/preferences");
}

export function submitFeedback(feedback: Record<string, any>) {
  return api("/api/feedback", {
    method: "POST",
    body: JSON.stringify(feedback),
  });
}

export function trackPageView(path: string) {
  return api("/api/analytics/view", {
    method: "POST",
    body: JSON.stringify({ path }),
  });
}
