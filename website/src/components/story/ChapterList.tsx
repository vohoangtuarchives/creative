import { useState, useEffect, useMemo } from "react";
import { motion } from "framer-motion";
import { ArrowUpDown, BookOpen, Lock, Sparkles, Eye } from "lucide-react";

interface Chapter {
  chapter_number: number;
  title: string;
  word_count?: number;
  isVip?: boolean;
  isNew?: boolean;
}

interface Props {
  novelSlug: string;
  chapters: Chapter[];
}

const CHAPTERS_PER_PAGE = 50;

export default function ChapterList({ novelSlug, chapters }: Props) {
  const [sortDesc, setSortDesc] = useState(true);
  const [page, setPage] = useState(0);
  const [readChapters, setReadChapters] = useState<Set<number>>(new Set());

  useEffect(() => {
    try {
      const raw = localStorage.getItem(`ch-read-${novelSlug}`);
      if (raw) setReadChapters(new Set(JSON.parse(raw)));
    } catch {}
  }, [novelSlug]);

  const sortedChapters = useMemo(() => {
    const sorted = [...chapters];
    if (sortDesc) sorted.reverse();
    return sorted;
  }, [chapters, sortDesc]);

  const totalPages = Math.ceil(sortedChapters.length / CHAPTERS_PER_PAGE);
  const displayedChapters = sortedChapters.slice(
    page * CHAPTERS_PER_PAGE,
    (page + 1) * CHAPTERS_PER_PAGE
  );

  const markAsRead = (chapterNumber: number) => {
    setReadChapters((prev) => {
      const next = new Set(prev);
      next.add(chapterNumber);
      localStorage.setItem(`ch-read-${novelSlug}`, JSON.stringify([...next]));
      return next;
    });
  };

  return (
    <div>
      {/* Toolbar */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2 text-sm text-text-secondary">
          <BookOpen className="w-4 h-4" />
          <span>{chapters.length} chương</span>
        </div>
        <button
          onClick={() => {
            setSortDesc((prev) => !prev);
            setPage(0);
          }}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-surface-2 border border-border text-sm text-text-muted hover:text-accent hover:border-accent transition-colors"
        >
          <ArrowUpDown className="w-3.5 h-3.5" />
          {sortDesc ? "Mới nhất" : "Cũ nhất"}
        </button>
      </div>

      {/* Chapter Grid */}
      <div className="space-y-1">
        {displayedChapters.map((ch, i) => {
          const isRead = readChapters.has(ch.chapter_number);
          return (
            <motion.a
              key={ch.chapter_number}
              href={ch.isVip ? "#" : `/truyen/${novelSlug}/chuong/${ch.chapter_number}`}
              onClick={(e) => {
                if (ch.isVip) {
                  e.preventDefault();
                  alert("Tính năng VIP đang phát triển. Vui lòng quay lại sau!");
                  return;
                }
                markAsRead(ch.chapter_number);
              }}
              className={`flex items-center gap-4 px-4 py-3 rounded-xl transition-all group relative overflow-hidden ${
                isRead
                  ? "bg-surface-2/50 text-text-muted hover:bg-surface-2"
                  : ch.isVip
                  ? "bg-surface border border-warning/30 text-text"
                  : "bg-surface border border-border hover:border-accent/40 text-text"
              }`}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: Math.min(i * 0.015, 0.3) }}
            >
              {ch.isVip && (
                <div className="absolute inset-0 bg-surface/40 backdrop-blur-[2px] flex items-center justify-center opacity-0 hover:opacity-100 transition-opacity z-10">
                  <div className="flex items-center gap-1.5 px-3 py-1.5 bg-warning/20 border border-warning/40 rounded-lg">
                    <Lock className="w-4 h-4 text-warning" />
                    <span className="text-xs font-medium text-warning">Mở khóa VIP</span>
                  </div>
                </div>
              )}
              <div
                className={`w-10 h-10 rounded-lg flex items-center justify-center text-sm font-bold shrink-0 transition-colors ${
                  isRead
                    ? "bg-surface text-text-muted"
                    : "bg-accent/10 text-accent"
                }`}
              >
                {ch.chapter_number}
              </div>

              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <h3
                    className={`font-medium truncate transition-colors ${
                      isRead ? "line-through opacity-60" : "group-hover:text-accent"
                    }`}
                  >
                    {ch.title}
                  </h3>
                  {ch.isVip && (
                    <span className="shrink-0 flex items-center gap-0.5 text-xs bg-warning/15 text-warning px-1.5 py-0.5 rounded-full font-medium">
                      <Lock className="w-3 h-3" />
                      VIP
                    </span>
                  )}
                  {ch.isNew && !isRead && (
                    <span className="shrink-0 text-xs bg-success/15 text-success px-1.5 py-0.5 rounded-full font-medium">
                      <Sparkles className="w-3 h-3 inline" />
                      Mới
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2 mt-0.5">
                  {ch.word_count && (
                    <span className="text-xs text-text-secondary">
                      {ch.word_count.toLocaleString("vi")} từ
                    </span>
                  )}
                  {isRead && (
                    <span className="text-xs text-text-secondary flex items-center gap-0.5">
                      <Eye className="w-3 h-3" />
                      Đã đọc
                    </span>
                  )}
                </div>
              </div>

              <svg
                className="w-5 h-5 text-text-muted group-hover:text-accent transition-colors shrink-0"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M9 5l7 7-7 7"
                />
              </svg>
            </motion.a>
          );
        })}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-2 mt-6">
          <button
            onClick={() => setPage((p) => Math.max(0, p - 1))}
            disabled={page === 0}
            className="px-3 py-1.5 rounded-lg bg-surface-2 border border-border text-sm text-text-muted hover:text-accent disabled:opacity-30 transition-colors"
          >
            Trước
          </button>
          <span className="text-sm text-text-secondary">
            Trang {page + 1} / {totalPages}
          </span>
          <button
            onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
            disabled={page >= totalPages - 1}
            className="px-3 py-1.5 rounded-lg bg-surface-2 border border-border text-sm text-text-muted hover:text-accent disabled:opacity-30 transition-colors"
          >
            Sau
          </button>
        </div>
      )}
    </div>
  );
}
