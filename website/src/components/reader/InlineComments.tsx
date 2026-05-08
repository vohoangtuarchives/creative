import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, Send } from "lucide-react";
import { createComment, getComments } from "../../lib/apiClient";

interface Comment {
  id: string;
  text: string;
  author_name: string;
  paragraph_index: number;
  created_at: string;
}

interface Props {
  novelSlug: string;
  chapterNumber: number;
}

const DRAFT_KEY = (slug: string, ch: number, para: number | null) =>
  `ch-comment-draft-${slug}-${ch}-${para ?? 'null'}`;

export default function InlineComments({ novelSlug, chapterNumber }: Props) {
  const [comments, setComments] = useState<Comment[]>([]);
  const [activePara, setActivePara] = useState<number | null>(null);
  const [inputText, setInputText] = useState("");

  // Load comments from API
  useEffect(() => {
    getComments(novelSlug, chapterNumber)
      .then((data) => setComments(data.comments || []))
      .catch(() => {});
  }, [novelSlug, chapterNumber]);

  // Listen for open-para-comments event from ReaderInit
  useEffect(() => {
    const handle = (e: Event) => {
      const detail = (e as CustomEvent).detail;
      if (detail?.novelSlug === novelSlug && detail?.chapterNumber === chapterNumber) {
        setActivePara(detail.paragraphIndex);
        // Restore draft if exists
        try {
          const draft = localStorage.getItem(DRAFT_KEY(novelSlug, chapterNumber, detail.paragraphIndex));
          if (draft) setInputText(draft);
        } catch {}
      }
    };
    window.addEventListener("open-para-comments", handle);
    return () => window.removeEventListener("open-para-comments", handle);
  }, [novelSlug, chapterNumber]);

  // Auto-save draft
  useEffect(() => {
    if (activePara === null) return;
    try {
      if (inputText.trim()) {
        localStorage.setItem(DRAFT_KEY(novelSlug, chapterNumber, activePara), inputText);
      } else {
        localStorage.removeItem(DRAFT_KEY(novelSlug, chapterNumber, activePara));
      }
    } catch {}
  }, [inputText, activePara, novelSlug, chapterNumber]);

  const addComment = async () => {
    if (!inputText.trim() || activePara === null) return;
    try {
      const newComment = await createComment(
        novelSlug,
        chapterNumber,
        activePara,
        inputText.trim()
      );
      setComments((prev) => [newComment, ...prev]);
      setInputText("");
      localStorage.removeItem(DRAFT_KEY(novelSlug, chapterNumber, activePara));
    } catch {
      // Fallback: add to local state only
      const fallback: Comment = {
        id: Date.now().toString(),
        text: inputText.trim(),
        author_name: "Độc giả",
        paragraph_index: activePara,
        created_at: new Date().toISOString(),
      };
      setComments((prev) => [fallback, ...prev]);
      setInputText("");
      localStorage.removeItem(DRAFT_KEY(novelSlug, chapterNumber, activePara));
    }
  };

  const paraComments = activePara !== null
    ? comments.filter((c) => c.paragraph_index === activePara)
    : [];

  return (
    <AnimatePresence>
      {activePara !== null && (
        <>
          <motion.div
            className="fixed inset-0 bg-black/50 backdrop-blur-sm z-[60]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setActivePara(null)}
          />
          <motion.div
            className="fixed bottom-0 left-0 right-0 z-[70] bg-surface border-t border-border rounded-t-2xl max-h-[70vh] flex flex-col"
            initial={{ y: "100%" }}
            animate={{ y: 0 }}
            exit={{ y: "100%" }}
            transition={{ type: "spring", damping: 25, stiffness: 300 }}
          >
            <div className="px-5 pt-5 pb-3 border-b border-border shrink-0">
              <div className="flex items-center justify-between">
                <h3 className="text-base font-semibold text-text">
                  Bình luận đoạn {activePara + 1}
                </h3>
                <button
                  onClick={() => setActivePara(null)}
                  className="text-sm text-text-muted hover:text-text transition-colors"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>
            <div className="flex-1 overflow-y-auto px-5 py-4 space-y-3">
              {paraComments.length === 0 ? (
                <p className="text-sm text-text-secondary text-center py-6">
                  Chưa có bình luận. Hãy là ngườii đầu tiên!
                </p>
              ) : (
                paraComments.map((c) => (
                  <div
                    key={c.id}
                    className="p-3 bg-surface-2 rounded-xl border border-border"
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-xs font-medium text-accent">
                        {c.author_name}
                      </span>
                      <span className="text-[10px] text-text-secondary">
                        {new Date(c.created_at).toLocaleDateString("vi-VN")}
                      </span>
                    </div>
                    <p className="text-sm text-text">{c.text}</p>
                  </div>
                ))
              )}
            </div>
            <div className="px-5 py-3 border-t border-border shrink-0">
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && addComment()}
                  placeholder="Viết bình luận..."
                  className="flex-1 px-4 py-2.5 bg-surface-2 border border-border rounded-xl text-sm text-text placeholder:text-text-muted focus:outline-none focus:border-accent"
                />
                <button
                  onClick={addComment}
                  disabled={!inputText.trim()}
                  className="w-10 h-10 rounded-xl bg-accent text-white flex items-center justify-center disabled:opacity-30 transition-opacity"
                >
                  <Send className="w-4 h-4" />
                </button>
              </div>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
