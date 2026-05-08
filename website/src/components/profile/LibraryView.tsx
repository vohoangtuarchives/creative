import { useState, useEffect, useMemo } from "react";
import { motion } from "framer-motion";
import { BookOpen, Bookmark, CheckCircle, Clock, Trash2 } from "lucide-react";
import { getBookmarks, removeBookmark, getReadingProgress } from "../../lib/apiClient";
import { getGenreColor } from "../story/genreColors";

interface Novel {
  slug: string;
  title: string;
  genre: string[];
  chapters_written: number;
  total_chapters_planned: number;
}

interface Props {
  novels: Novel[];
}

type Tab = "all" | "reading" | "completed" | "dropped";

const TABS = [
  { id: "all" as Tab, label: "Tất cả", icon: Bookmark },
  { id: "reading" as Tab, label: "Đang đọc", icon: BookOpen },
  { id: "completed" as Tab, label: "Hoàn thành", icon: CheckCircle },
  { id: "dropped" as Tab, label: "Bỏ dở", icon: Clock },
];

export default function LibraryView({ novels }: Props) {
  const [activeTab, setActiveTab] = useState<Tab>("all");
  const [bookmarks, setBookmarks] = useState<any[]>([]);
  const [readMap, setReadMap] = useState<Record<string, number[]>>({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getBookmarks()
      .then((data) => {
        setBookmarks(data.bookmarks || []);
        // Load reading progress for each bookmarked novel
        const slugs = (data.bookmarks || []).map((b: any) => b.novel?.slug).filter(Boolean);
        Promise.all(
          slugs.map((slug: string) =>
            getReadingProgress(slug)
              .then((d) => ({ slug, chapters: d.chapters_read || [] }))
              .catch(() => ({ slug, chapters: [] }))
          )
        ).then((results) => {
          const map: Record<string, number[]> = {};
          results.forEach((r) => {
            map[r.slug] = r.chapters;
          });
          setReadMap(map);
          setLoading(false);
        });
      })
      .catch(() => {
        // Fallback localStorage
        try {
          const lib = JSON.parse(localStorage.getItem("ch-library") || "[]");
          const reads: Record<string, number[]> = {};
          for (const slug of lib) {
            const raw = localStorage.getItem(`ch-read-${slug}`);
            if (raw) reads[slug] = JSON.parse(raw);
          }
          setReadMap(reads);
          // Convert to bookmarks format
          setBookmarks(
            lib.map((slug: string) => {
              const n = novels.find((x) => x.slug === slug);
              return { novel: n || { slug, title: slug, genre: [], total_chapters_planned: 0 }, status: "reading" };
            })
          );
        } catch {}
        setLoading(false);
      });
  }, [novels]);

  const filtered = useMemo(() => {
    if (activeTab === "all") return bookmarks;
    return bookmarks.filter((b) => {
      const status = b.status || "reading";
      if (activeTab === "reading") return status === "reading";
      if (activeTab === "completed") return status === "completed";
      if (activeTab === "dropped") return status === "dropped";
      return true;
    });
  }, [bookmarks, activeTab]);

  const removeFromLibrary = async (slug: string) => {
    try {
      await removeBookmark(slug);
    } catch {}
    setBookmarks((prev) => prev.filter((b) => b.novel?.slug !== slug));
    // Sync localStorage
    try {
      const lib = new Set(JSON.parse(localStorage.getItem("ch-library") || "[]"));
      lib.delete(slug);
      localStorage.setItem("ch-library", JSON.stringify([...lib]));
    } catch {}
  };

  if (loading) {
    return (
      <div className="space-y-3 animate-pulse">
        {[1, 2, 3].map((i) => (
          <div key={i} className="h-24 bg-surface-2 rounded-xl" />
        ))}
      </div>
    );
  }

  if (bookmarks.length === 0) {
    return (
      <div className="text-center py-16">
        <div className="text-4xl mb-3">📚</div>
        <h3 className="text-lg font-semibold text-text mb-1">Thư viện trống</h3>
        <p className="text-sm text-text-secondary mb-4">
          Thêm truyện vào thư viện để theo dõi tiến độ đọc
        </p>
        <a
          href="/truyen"
          className="inline-flex items-center gap-2 px-5 py-2.5 bg-accent text-white rounded-xl text-sm font-medium hover:opacity-90 transition-opacity"
        >
          Khám phá truyện
        </a>
      </div>
    );
  }

  return (
    <div>
      <div className="flex gap-1 mb-6 bg-surface-2 rounded-xl p-1">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex-1 flex items-center justify-center gap-1.5 py-2 rounded-lg text-sm font-medium transition-all ${
              activeTab === tab.id
                ? "bg-surface text-accent shadow-sm"
                : "text-text-muted hover:text-text"
            }`}
          >
            <tab.icon className="w-4 h-4" />
            <span className="hidden sm:inline">{tab.label}</span>
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {filtered.map((bookmark, i) => {
          const novel = bookmark.novel;
          if (!novel) return null;
          const read = readMap[novel.slug] || [];
          const maxRead = read.length > 0 ? Math.max(...read) : 0;
          const progress = Math.round(
            (maxRead / (novel.total_chapters_planned || 1)) * 100
          );
          return (
            <motion.div
              key={novel.slug}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: Math.min(i * 0.05, 0.3) }}
              className="group flex gap-4 p-4 bg-surface border border-border rounded-xl hover:border-accent/40 transition-all"
            >
              <a
                href={`/truyen/${novel.slug}`}
                className={`w-16 h-22 shrink-0 rounded-lg book-gradient-${(novel.slug.length % 5) + 1} border border-white/10 flex flex-col items-center justify-center p-1.5 text-center shadow-sm hover:shadow-md transition-shadow`}
              >
                <span className="text-white font-bold text-[8px] leading-tight line-clamp-4 drop-shadow-md">{novel.title}</span>
              </a>
              <div className="flex-1 min-w-0">
                <div className="flex items-start justify-between gap-2">
                  <a
                    href={`/truyen/${novel.slug}`}
                    className="font-semibold text-text group-hover:text-accent transition-colors truncate"
                  >
                    {novel.title}
                  </a>
                  <button
                    onClick={() => removeFromLibrary(novel.slug)}
                    className="opacity-0 group-hover:opacity-100 text-text-muted hover:text-danger transition-opacity p-1"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
                <div className="flex flex-wrap gap-1 mt-1">
                  {(novel.genre || []).slice(0, 2).map((g: string) => {
                    const color = getGenreColor(g);
                    return (
                      <span
                        key={g}
                        className="px-1.5 py-0.5 rounded text-[10px] font-medium"
                        style={{
                          backgroundColor: color.bg,
                          color: color.text,
                        }}
                      >
                        {g}
                      </span>
                    );
                  })}
                </div>
                <div className="mt-2">
                  <div className="flex justify-between text-xs text-text-secondary mb-1">
                    <span>
                      {maxRead} / {novel.total_chapters_planned || 0} chương
                    </span>
                    <span className="text-accent font-medium">{progress}%</span>
                  </div>
                  <div className="h-1.5 bg-surface-2 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-accent rounded-full transition-all"
                      style={{ width: `${progress}%` }}
                    />
                  </div>
                </div>
                {maxRead > 0 && (
                  <a
                    href={`/truyen/${novel.slug}/chuong/${maxRead + 1}`}
                    className="inline-flex items-center gap-1 mt-2 text-xs text-accent hover:opacity-80 transition-opacity"
                  >
                    <BookOpen className="w-3 h-3" />
                    Tiếp tục chương {maxRead + 1}
                  </a>
                )}
              </div>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
