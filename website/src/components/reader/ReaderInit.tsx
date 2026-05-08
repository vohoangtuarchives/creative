import { useEffect, useRef } from "react";
import { loadSettings, applyReaderStyles, applyTheme } from "./readerUtils";
import { trackReadingProgress, getReactions, toggleReaction, getComments } from "../../lib/apiClient";

interface Props {
  novelSlug: string;
  chapterNumber: number;
  novelTitle: string;
  chapterTitle: string;
}

export default function ReaderInit({
  novelSlug,
  chapterNumber,
  novelTitle,
  chapterTitle,
}: Props) {
  const hasTracked = useRef(false);
  const scrollInterval = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    // 1. Apply settings
    const settings = loadSettings();
    applyTheme(settings.theme);
    const readerContent = document.getElementById("reader-content");
    if (readerContent) {
      applyReaderStyles(readerContent, settings);
    }

    const handleSettingsChange = (e: Event) => {
      const s = (e as CustomEvent).detail;
      applyTheme(s.theme);
      if (readerContent) applyReaderStyles(readerContent, s);
    };
    window.addEventListener("reader-settings-change", handleSettingsChange);

    // 2. Track reading via API + localStorage fallback
    if (!hasTracked.current) {
      hasTracked.current = true;
      trackReading(novelSlug, novelTitle, chapterNumber, chapterTitle);
      trackReadingProgress(novelSlug, chapterNumber).catch(() => {});
    }

    // 3. Auto scroll
    if (settings.autoScroll !== "off") {
      const speeds: Record<string, number> = {
        slow: 50,
        medium: 30,
        fast: 15,
      };
      const speed = speeds[settings.autoScroll] || 30;
      scrollInterval.current = setInterval(() => {
        window.scrollBy({ top: 1, behavior: "auto" });
      }, speed);
    }

    // 4. Setup reactions
    const cleanupReactions = setupReactions(novelSlug, chapterNumber);

    // 5. Setup comment buttons
    const cleanupComments = setupCommentButtons(novelSlug, chapterNumber);

    return () => {
      window.removeEventListener(
        "reader-settings-change",
        handleSettingsChange
      );
      if (scrollInterval.current) clearInterval(scrollInterval.current);
      cleanupReactions?.();
      cleanupComments?.();
    };
  }, [novelSlug, chapterNumber, novelTitle, chapterTitle]);

  return null;
}

function setupReactions(novelSlug: string, chapterNumber: number) {
  const STORAGE_KEY_BASE = `ch-reactions-${novelSlug}-${chapterNumber}`;
  const STORAGE_KEY_ME = STORAGE_KEY_BASE + "-me";

  const getLocalReactions = () => {
    try { return JSON.parse(localStorage.getItem(STORAGE_KEY_BASE) || "{}"); } catch { return {}; }
  };
  const saveLocalReactions = (data: any) => localStorage.setItem(STORAGE_KEY_BASE, JSON.stringify(data));
  const getLocalMyReactions = () => {
    try { return JSON.parse(localStorage.getItem(STORAGE_KEY_ME) || "{}"); } catch { return {}; }
  };
  const saveLocalMyReactions = (data: any) => localStorage.setItem(STORAGE_KEY_ME, JSON.stringify(data));

  let reactions = getLocalReactions();
  let myReactions = getLocalMyReactions();

  // Load from API and merge
  getReactions(novelSlug, chapterNumber)
    .then((data: any) => {
      const apiReactions: Record<number, Record<string, number>> = {};
      (data.reactions || []).forEach((r: any) => {
        if (!apiReactions[r.paragraph_index]) apiReactions[r.paragraph_index] = {};
        apiReactions[r.paragraph_index][r.emoji] = (apiReactions[r.paragraph_index][r.emoji] || 0) + 1;
      });
      // Merge: API counts take precedence, but keep local my-reactions
      reactions = { ...reactions, ...apiReactions };
      saveLocalReactions(reactions);
      updateReactionButtons();
    })
    .catch(() => {});

  const updateReactionButtons = () => {
    const allCounts = Object.values(reactions).flatMap((r: any) => Object.values(r)) as number[];
    const maxCount = Math.max(1, ...allCounts);

    document.querySelectorAll<HTMLElement>(".para-react-btn").forEach((btn) => {
      const para = parseInt(btn.getAttribute("data-para") || "0");
      const emoji = btn.getAttribute("data-emoji") || "";
      const count = reactions[para]?.[emoji] || 0;
      const isMine = myReactions[para] === emoji;

      btn.className = `para-react-btn flex items-center gap-0.5 px-2 py-0.5 rounded-full text-sm border transition-all ${
        isMine
          ? "bg-accent/20 border-accent text-accent"
          : count > 0
          ? "bg-surface-2 border-border text-text-muted"
          : "border-transparent hover:bg-surface-2 hover:border-border"
      }`;

      const existingCount = btn.querySelector(".react-count");
      if (count > 0) {
        if (existingCount) existingCount.textContent = String(count);
        else {
          const span = document.createElement("span");
          span.className = "react-count text-xs font-medium";
          span.textContent = String(count);
          btn.appendChild(span);
        }
      } else if (existingCount) existingCount.remove();
    });

    document.querySelectorAll<HTMLElement>("[data-para-index]").forEach((el) => {
      const para = parseInt(el.getAttribute("data-para-index") || "0");
      const total = Object.values(reactions[para] || {}).reduce((a: number, b: number) => a + b, 0);
      const intensity = total / maxCount;
      el.style.backgroundColor = intensity > 0.3 ? `rgba(255, 111, 0, ${intensity * 0.06})` : "";
    });
  };

  const handleReactionClick = async (e: Event) => {
    const btn = e.currentTarget as HTMLElement;
    e.preventDefault();
    e.stopPropagation();
    const para = parseInt(btn.getAttribute("data-para") || "0");
    const emoji = btn.getAttribute("data-emoji") || "";

    if (!reactions[para]) reactions[para] = {};
    const oldEmoji = myReactions[para];
    if (oldEmoji && oldEmoji !== emoji) {
      reactions[para][oldEmoji] = Math.max(0, (reactions[para][oldEmoji] || 0) - 1);
    }
    if (oldEmoji !== emoji) {
      reactions[para][emoji] = (reactions[para][emoji] || 0) + 1;
      myReactions[para] = emoji;
    }

    saveLocalReactions(reactions);
    saveLocalMyReactions(myReactions);
    updateReactionButtons();

    // Sync to API
    toggleReaction(novelSlug, chapterNumber, para, emoji).catch(() => {});
  };

  document.querySelectorAll<HTMLElement>(".para-react-btn").forEach((btn) => {
    btn.addEventListener("click", handleReactionClick);
  });

  updateReactionButtons();

  return () => {
    document.querySelectorAll<HTMLElement>(".para-react-btn").forEach((btn) => {
      btn.removeEventListener("click", handleReactionClick);
    });
  };
}

function setupCommentButtons(novelSlug: string, chapterNumber: number) {
  const paras = document.querySelectorAll<HTMLElement>("[data-para-index]");
  const handlers: Array<{ el: HTMLElement; fn: () => void }> = [];

  // Load comment counts from API
  getComments(novelSlug, chapterNumber)
    .then((data: any) => {
      const apiComments: Record<number, number> = {};
      (data.comments || []).forEach((c: any) => {
        apiComments[c.paragraph_index] = (apiComments[c.paragraph_index] || 0) + 1;
      });
      paras.forEach((para) => {
        const idx = parseInt(para.getAttribute("data-para-index") || "0");
        const count = apiComments[idx] || 0;
        const countEl = para.querySelector(`.comment-count-${idx}`);
        if (countEl) countEl.textContent = count > 0 ? String(count) : "";
      });
    })
    .catch(() => {});

  paras.forEach((para) => {
    const idx = parseInt(para.getAttribute("data-para-index") || "0");

    const btn = document.createElement("button");
    btn.className =
      "ml-2 opacity-0 group-hover/para:opacity-100 transition-opacity text-text-muted hover:text-accent text-xs flex items-center gap-1";
    btn.innerHTML = `💬 <span class="comment-count-${idx}"></span>`;
    btn.title = "Bình luận đoạn này";

    const reactionRow = para.querySelector(".flex.items-center.gap-1.mt-0\.5");
    if (reactionRow) reactionRow.appendChild(btn);

    const openComments = () => {
      window.dispatchEvent(
        new CustomEvent("open-para-comments", {
          detail: { novelSlug, chapterNumber, paragraphIndex: idx },
        })
      );
    };

    btn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      openComments();
    });

    handlers.push({ el: btn, fn: openComments });

    // Fallback: update from localStorage
    try {
      const raw = localStorage.getItem(`ch-comments-${novelSlug}-${chapterNumber}`);
      if (raw) {
        const comments = JSON.parse(raw);
        const count = (comments[idx] || []).length;
        const countEl = para.querySelector(`.comment-count-${idx}`);
        if (countEl && !countEl.textContent) countEl.textContent = count > 0 ? String(count) : "";
      }
    } catch {}
  });

  return () => {
    handlers.forEach(({ el }) => el.remove());
  };
}

function trackReading(
  slug: string,
  title: string,
  chapterNum: number,
  chapterTitle: string
) {
  const today = new Date().toISOString().split("T")[0];
  const timestamp = new Date().toISOString();

  try {
    const key = `ch-read-${slug}`;
    const existing: number[] = JSON.parse(localStorage.getItem(key) || "[]");
    if (!existing.includes(chapterNum)) {
      existing.push(chapterNum);
      existing.sort((a, b) => a - b);
      localStorage.setItem(key, JSON.stringify(existing));
    }
  } catch {}

  try {
    const slugs: string[] = JSON.parse(
      localStorage.getItem("ch-read-slugs") || "[]"
    );
    if (!slugs.includes(slug)) {
      slugs.push(slug);
      localStorage.setItem("ch-read-slugs", JSON.stringify(slugs));
    }
  } catch {}

  try {
    const history: any[] = JSON.parse(
      localStorage.getItem("ch-history") || "[]"
    );
    history.unshift({
      novelSlug: slug,
      novelTitle: title,
      chapterNumber: chapterNum,
      chapterTitle: chapterTitle || `Chương ${chapterNum}`,
      timestamp,
    });
    if (history.length > 200) history.length = 200;
    localStorage.setItem("ch-history", JSON.stringify(history));
  } catch {}

  try {
    const streakData: Record<string, number> = JSON.parse(
      localStorage.getItem("ch-streak-data") || "{}"
    );
    streakData[today] = (streakData[today] || 0) + 1;
    localStorage.setItem("ch-streak-data", JSON.stringify(streakData));
  } catch {}
}
