import { useState, useEffect, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";

const REACTIONS = [
  { emoji: "😂", label: "Haha" },
  { emoji: "😭", label: "Buồn" },
  { emoji: "🔥", label: "Hot" },
  { emoji: "❤️", label: "Thích" },
  { emoji: "😮", label: "Wow" },
];

interface ReactionData {
  paragraphIndex: number;
  emoji: string;
  count: number;
}

interface Props {
  novelSlug: string;
  chapterNumber: number;
  paragraphCount: number;
}

function getStorageKey(novelSlug: string, chapterNumber: number) {
  return `ch-reactions-${novelSlug}-${chapterNumber}`;
}

export default function InlineReactions({ novelSlug, chapterNumber, paragraphCount }: Props) {
  const [reactions, setReactions] = useState<Record<number, Record<string, number>>>({});
  const [selectedPara, setSelectedPara] = useState<number | null>(null);
  const [myReactions, setMyReactions] = useState<Record<number, string>>({});

  useEffect(() => {
    try {
      const raw = localStorage.getItem(getStorageKey(novelSlug, chapterNumber));
      if (raw) setReactions(JSON.parse(raw));
      const myRaw = localStorage.getItem(getStorageKey(novelSlug, chapterNumber) + "-me");
      if (myRaw) setMyReactions(JSON.parse(myRaw));
    } catch {}
  }, [novelSlug, chapterNumber]);

  const saveReactions = useCallback(
    (next: Record<number, Record<string, number>>) => {
      setReactions(next);
      localStorage.setItem(getStorageKey(novelSlug, chapterNumber), JSON.stringify(next));
    },
    [novelSlug, chapterNumber]
  );

  const handleReact = useCallback(
    (paraIndex: number, emoji: string) => {
      setMyReactions((prev) => {
        const next = { ...prev, [paraIndex]: emoji };
        localStorage.setItem(
          getStorageKey(novelSlug, chapterNumber) + "-me",
          JSON.stringify(next)
        );
        return next;
      });

      setReactions((prev) => {
        const paraReactions = { ...prev[paraIndex] };
        // Remove old reaction if exists
        const oldEmoji = myReactions[paraIndex];
        if (oldEmoji && oldEmoji !== emoji) {
          paraReactions[oldEmoji] = Math.max(0, (paraReactions[oldEmoji] || 0) - 1);
        }
        // Add new reaction
        if (oldEmoji !== emoji) {
          paraReactions[emoji] = (paraReactions[emoji] || 0) + 1;
        }
        const next = { ...prev, [paraIndex]: paraReactions };
        localStorage.setItem(getStorageKey(novelSlug, chapterNumber), JSON.stringify(next));
        return next;
      });

      setSelectedPara(null);
    },
    [novelSlug, chapterNumber, myReactions]
  );

  // Find max reaction count for heatmap
  const maxCount = Math.max(
    1,
    ...Object.values(reactions).flatMap((r) => Object.values(r))
  );

  // Render reaction bars for each paragraph
  return (
    <>
      {Array.from({ length: paragraphCount }, (_, i) => {
        const paraReactions = reactions[i] || {};
        const totalReactions = Object.values(paraReactions).reduce((a, b) => a + b, 0);
        const myReaction = myReactions[i];
        const heatmapIntensity = totalReactions / maxCount;

        return (
          <div key={i} className="relative group/para">
            {/* Heatmap glow for popular paragraphs */}
            {heatmapIntensity > 0.3 && (
              <div
                className="absolute inset-0 -mx-2 rounded-lg pointer-events-none transition-opacity"
                style={{
                  backgroundColor: `rgba(255, 111, 0, ${heatmapIntensity * 0.08})`,
                  boxShadow: heatmapIntensity > 0.7
                    ? `0 0 20px rgba(255, 111, 0, ${heatmapIntensity * 0.15})`
                    : "none",
                }}
              />
            )}

            {/* Paragraph content slot - will be filled by parent */}
            <div data-para-index={i} className="relative" />

            {/* Reaction bar */}
            <div className="flex items-center gap-1 mt-1 mb-3 opacity-0 group-hover/para:opacity-100 transition-opacity min-h-[28px]">
              {REACTIONS.map((r) => {
                const count = paraReactions[r.emoji] || 0;
                const isMine = myReaction === r.emoji;
                return (
                  <button
                    key={r.emoji}
                    onClick={() => handleReact(i, r.emoji)}
                    className={`flex items-center gap-0.5 px-2 py-1 rounded-full text-sm border transition-all hover:scale-105 ${
                      isMine
                        ? "bg-accent/20 border-accent text-accent"
                        : count > 0
                        ? "bg-surface-2 border-border text-text-muted hover:border-accent/40"
                        : "bg-transparent border-transparent text-text-muted hover:bg-surface-2 hover:border-border"
                    }`}
                    title={r.label}
                  >
                    <span>{r.emoji}</span>
                    {count > 0 && <span className="text-xs font-medium">{count}</span>}
                  </button>
                );
              })}
            </div>
          </div>
        );
      })}
    </>
  );
}

// Floating reaction picker for selected text
export function TextSelectionReactionPicker({
  novelSlug,
  chapterNumber,
}: {
  novelSlug: string;
  chapterNumber: number;
}) {
  const [position, setPosition] = useState<{ x: number; y: number } | null>(null);

  useEffect(() => {
    const handleSelection = () => {
      const sel = window.getSelection();
      if (sel && !sel.isCollapsed) {
        const range = sel.getRangeAt(0);
        const rect = range.getBoundingClientRect();
        setPosition({
          x: rect.left + rect.width / 2,
          y: rect.top - 50,
        });
      } else {
        setPosition(null);
      }
    };

    document.addEventListener("selectionchange", handleSelection);
    return () => document.removeEventListener("selectionchange", handleSelection);
  }, []);

  const handleReact = (emoji: string) => {
    // Find which paragraph the selection is in
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed) return;
    const node = sel.anchorNode;
    const para = node?.parentElement?.closest("[data-para-index]");
    if (para) {
      const index = parseInt(para.getAttribute("data-para-index") || "-1");
      if (index >= 0) {
        // Dispatch custom event for InlineReactions to handle
        window.dispatchEvent(
          new CustomEvent("reader-react", {
            detail: { paragraphIndex: index, emoji },
          })
        );
      }
    }
    window.getSelection()?.removeAllRanges();
    setPosition(null);
  };

  return (
    <AnimatePresence>
      {position && (
        <motion.div
          className="fixed z-50 flex items-center gap-1 bg-surface border border-border rounded-full px-2 py-1.5 shadow-xl"
          style={{
            left: position.x,
            top: position.y,
            transform: "translateX(-50%)",
          }}
          initial={{ opacity: 0, scale: 0.8, y: 10 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.8, y: 10 }}
          transition={{ type: "spring", damping: 20 }}
        >
          {REACTIONS.map((r) => (
            <motion.button
              key={r.emoji}
              onClick={() => handleReact(r.emoji)}
              className="w-8 h-8 flex items-center justify-center rounded-full hover:bg-surface-2 transition-colors text-lg"
              whileTap={{ scale: 0.8 }}
              title={r.label}
            >
              {r.emoji}
            </motion.button>
          ))}
        </motion.div>
      )}
    </AnimatePresence>
  );
}
