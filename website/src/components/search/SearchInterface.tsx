import { useState, useEffect, useMemo, useCallback, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Search,
  X,
  Clock,
  TrendingUp,
  Sparkles,
  SlidersHorizontal,
  Filter,
  Star,
  BookOpen,
} from "lucide-react";
import { getGenreColor } from "../story/genreColors";


interface Novel {
  slug: string;
  title: string;
  genre: string[];
  status: string;
  chapters_written: number;
  total_chapters_planned: number;
  characters?: any[];
}

interface Props {
  novels: Novel[];
}

const TRENDING_SEARCHES = [
  "Tiên hiệp hay nhất 2025",
  "Truyện AI viết",
  "Ngôn tình sủng",
  "Huyền huyễn hệ thống",
  "Đô thị tu chân",
  "Truyện buồn về chia tay",
  "Nhân vật nữ mạnh",
];

const AI_SUGGESTIONS = [
  { type: "natural", label: "Truyện có nhân vật nữ mạnh không cần cứu", icon: "👸" },
  { type: "emotion", label: "Truyện buồn về chia tay", icon: "💔" },
  { type: "scene", label: "Chương nhân vật phản diện thành công", icon: "😈" },
  { type: "natural", label: "Truyện hài hước về cuộc sống văn phòng", icon: "😂" },
  { type: "emotion", label: "Truyện ấm áp về tình bạn", icon: "🤝" },
];

const GENRES = [
  "Tiên hiệp", "Đô thị", "Ngôn tình", "Huyền huyễn",
  "Khoa học viễn tưởng", "Kinh dị", "Lịch sử", "Hài hước",
];

const STATUSES = ["Tất cả", "Đang ra", "Hoàn thành", "Tạm dừng"];
const CHAPTER_RANGES = [
  { label: "1–50", min: 1, max: 50 },
  { label: "51–200", min: 51, max: 200 },
  { label: "200–500", min: 200, max: 500 },
  { label: "500+", min: 500, max: Infinity },
];
const RATINGS = ["Tất cả", "4.0+", "4.5+", "5.0"];
const LANGUAGES = ["Tiếng Việt", "Dịch Trung", "Dịch Anh"];

const RECENT_KEY = "ch-search-recent";

export default function SearchInterface({ novels }: Props) {
  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [isFocused, setIsFocused] = useState(true);
  const [showFilters, setShowFilters] = useState(false);
  const [recentSearches, setRecentSearches] = useState<string[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);

  // Debounce 300ms
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(query), 300);
    return () => clearTimeout(timer);
  }, [query]);

  // Filters
  const [selectedGenres, setSelectedGenres] = useState<string[]>([]);
  const [selectedStatus, setSelectedStatus] = useState("Tất cả");
  const [selectedChapterRange, setSelectedChapterRange] = useState<string | null>(null);
  const [selectedRating, setSelectedRating] = useState("Tất cả");
  const [selectedLangs, setSelectedLangs] = useState<string[]>(["Tiếng Việt"]);
  const [hideRead, setHideRead] = useState(false);
  const [apiResults, setApiResults] = useState<Novel[] | null>(null);
  const [isSearchingAPI, setIsSearchingAPI] = useState(false);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(RECENT_KEY);
      if (raw) setRecentSearches(JSON.parse(raw));
    } catch {}
    inputRef.current?.focus();
  }, []);

  const saveRecent = useCallback((q: string) => {
    if (!q.trim()) return;
    setRecentSearches((prev) => {
      const next = [q, ...prev.filter((s) => s !== q)].slice(0, 8);
      localStorage.setItem(RECENT_KEY, JSON.stringify(next));
      return next;
    });
  }, []);

  const removeRecent = useCallback((q: string) => {
    setRecentSearches((prev) => {
      const next = prev.filter((s) => s !== q);
      localStorage.setItem(RECENT_KEY, JSON.stringify(next));
      return next;
    });
  }, []);

  const readSlugs = useMemo(() => {
    try {
      return new Set(JSON.parse(localStorage.getItem("ch-read-slugs") || "[]"));
    } catch {
      return new Set<string>();
    }
  }, []);

  const filteredNovels = useMemo(() => {
    let results = novels;

    // Text search
    if (debouncedQuery.trim()) {
      const q = debouncedQuery.toLowerCase();
      results = results.filter(
        (n) =>
          n.title.toLowerCase().includes(q) ||
          n.genre.some((g) => g.toLowerCase().includes(q)) ||
          n.characters?.some((c: any) =>
            c.name?.toLowerCase().includes(q)
          )
      );
    }

    // Genre filter
    if (selectedGenres.length > 0) {
      results = results.filter((n) =>
        selectedGenres.some((g) => n.genre.includes(g))
      );
    }

    // Status filter
    if (selectedStatus !== "Tất cả") {
      const statusMap: Record<string, string> = {
        "Đang ra": "ongoing",
        "Hoàn thành": "completed",
        "Tạm dừng": "hiatus",
      };
      const target = statusMap[selectedStatus];
      results = results.filter((n) => n.status?.toLowerCase() === target);
    }

    // Chapter range
    if (selectedChapterRange) {
      const range = CHAPTER_RANGES.find((r) => r.label === selectedChapterRange);
      if (range) {
        results = results.filter(
          (n) =>
            n.chapters_written >= range.min && n.chapters_written <= range.max
        );
      }
    }

    // Hide read
    if (hideRead) {
      results = results.filter((n) => !readSlugs.has(n.slug));
    }

    // Merge API results if available (dedupe by slug)
    if (apiResults && debouncedQuery.trim()) {
      const existingSlugs = new Set(results.map((r) => r.slug));
      const merged = [...results, ...apiResults.filter((a) => !existingSlugs.has(a.slug))];
      return merged;
    }

    return results;
  }, [
    novels,
    query,
    selectedGenres,
    selectedStatus,
    selectedChapterRange,
    selectedRating,
    hideRead,
    readSlugs,
    apiResults,
  ]);

  const handleSearch = async (q: string) => {
    setQuery(q);
    saveRecent(q);
    setIsFocused(false);
    setApiResults(null);
    
    // Also search via API for deeper results
    if (q.trim()) {
      setIsSearchingAPI(true);
      try {
        const data = await searchNovels(q, 20);
        const novels: Novel[] = (data.novels || []).map((n: any) => ({
          slug: n.slug,
          title: n.title,
          genre: n.genre || [],
          status: n.status,
          chapters_written: n.chapters_written || 0,
          total_chapters_planned: n.total_chapters_planned || 0,
          characters: n.characters || [],
        }));
        setApiResults(novels);
      } catch {
        setApiResults([]);
      } finally {
        setIsSearchingAPI(false);
      }
    }
  };

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      {/* Search Bar */}
      <div className="relative mb-6">
        <div
          className={`flex items-center gap-3 px-4 py-3 bg-surface border rounded-xl transition-all ${
            isFocused ? "border-accent ring-2 ring-accent/20" : "border-border"
          }`}
        >
          <Search className="w-5 h-5 text-text-muted shrink-0" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onFocus={() => setIsFocused(true)}
            onKeyDown={(e) => {
              if (e.key === "Enter") handleSearch(query);
            }}
            placeholder="Tìm truyện, thể loại, nhân vật..."
            className="flex-1 bg-transparent text-text placeholder:text-text-muted outline-none text-base"
          />
          {query && (
            <button
              onClick={() => {
                setQuery("");
                inputRef.current?.focus();
              }}
              className="text-text-muted hover:text-text transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          )}
          <button
            onClick={() => setShowFilters((p) => !p)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm transition-colors ${
              showFilters
                ? "bg-accent/15 text-accent"
                : "bg-surface-2 text-text-muted hover:text-text"
            }`}
          >
            <SlidersHorizontal className="w-4 h-4" />
            <span className="hidden sm:inline">Lọc</span>
          </button>
        </div>
      </div>

      {/* AI Semantic Search Suggestions */}
      {isFocused && !query && (
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-6"
        >
          <div className="flex items-center gap-2 mb-3">
            <Sparkles className="w-4 h-4 text-accent" />
            <span className="text-sm font-medium text-text">Tìm kiếm ngữ nghĩa AI</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {AI_SUGGESTIONS.map((s) => (
              <button
                key={s.label}
                onClick={() => handleSearch(s.label)}
                className="flex items-center gap-1.5 px-3 py-2 bg-surface-2 border border-border rounded-xl text-sm text-text-muted hover:border-accent/40 hover:text-text transition-colors"
              >
                <span>{s.icon}</span>
                <span>{s.label}</span>
              </button>
            ))}
          </div>
        </motion.div>
      )}

      {/* Recent + Trending */}
      {isFocused && !query && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="grid grid-cols-1 sm:grid-cols-2 gap-6"
        >
          {recentSearches.length > 0 && (
            <div>
              <div className="flex items-center gap-2 mb-3">
                <Clock className="w-4 h-4 text-text-muted" />
                <span className="text-sm font-medium text-text">Tìm gần đây</span>
              </div>
              <div className="space-y-1">
                {recentSearches.map((s) => (
                  <div
                    key={s}
                    className="flex items-center justify-between px-3 py-2 rounded-lg hover:bg-surface-2 transition-colors group"
                  >
                    <button
                      onClick={() => handleSearch(s)}
                      className="flex-1 text-left text-sm text-text-muted hover:text-text transition-colors"
                    >
                      {s}
                    </button>
                    <button
                      onClick={() => removeRecent(s)}
                      className="opacity-0 group-hover:opacity-100 text-text-muted hover:text-text transition-opacity"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
          <div>
            <div className="flex items-center gap-2 mb-3">
              <TrendingUp className="w-4 h-4 text-accent" />
              <span className="text-sm font-medium text-text">Tìm kiếm hot</span>
            </div>
            <div className="space-y-1">
              {TRENDING_SEARCHES.map((s, i) => (
                <button
                  key={s}
                  onClick={() => handleSearch(s)}
                  className="w-full flex items-center gap-3 px-3 py-2 rounded-lg hover:bg-surface-2 transition-colors text-left"
                >
                  <span
                    className={`w-5 h-5 rounded flex items-center justify-center text-xs font-bold ${
                      i < 3
                        ? "bg-accent/15 text-accent"
                        : "bg-surface-2 text-text-muted"
                    }`}
                  >
                    {i + 1}
                  </span>
                  <span className="text-sm text-text-muted hover:text-text transition-colors">
                    {s}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </motion.div>
      )}

      {/* Filter Panel */}
      <AnimatePresence>
        {showFilters && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden mb-6"
          >
            <div className="p-4 bg-surface border border-border rounded-xl space-y-5">
              {/* Genre */}
              <div>
                <label className="text-sm font-medium text-text-secondary mb-2 flex items-center gap-1.5">
                  <Filter className="w-3.5 h-3.5" />
                  Thể loại
                </label>
                <div className="flex flex-wrap gap-2">
                  {GENRES.map((g) => {
                    const isSelected = selectedGenres.includes(g);
                    const color = getGenreColor(g);
                    return (
                      <button
                        key={g}
                        onClick={() =>
                          setSelectedGenres((prev) =>
                            isSelected
                              ? prev.filter((x) => x !== g)
                              : [...prev, g]
                          )
                        }
                        className={`px-3 py-1.5 rounded-full text-sm border transition-all ${
                          isSelected
                            ? "border-transparent font-medium"
                            : "bg-surface-2 border-border text-text-muted hover:border-accent/40"
                        }`}
                        style={
                          isSelected
                            ? {
                                backgroundColor: color.bg,
                                color: color.text,
                                borderColor: color.text + "40",
                              }
                            : undefined
                        }
                      >
                        {g}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Status + Chapter Range + Rating row */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="text-sm font-medium text-text-secondary mb-2 block">
                    Trạng thái
                  </label>
                  <div className="flex flex-wrap gap-2">
                    {STATUSES.map((s) => (
                      <button
                        key={s}
                        onClick={() => setSelectedStatus(s)}
                        className={`px-3 py-1.5 rounded-lg text-sm border transition-all ${
                          selectedStatus === s
                            ? "bg-accent/15 border-accent text-accent"
                            : "bg-surface-2 border-border text-text-muted hover:border-accent/40"
                        }`}
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="text-sm font-medium text-text-secondary mb-2 block">
                    Số chương
                  </label>
                  <div className="flex flex-wrap gap-2">
                    {CHAPTER_RANGES.map((r) => (
                      <button
                        key={r.label}
                        onClick={() =>
                          setSelectedChapterRange((prev) =>
                            prev === r.label ? null : r.label
                          )
                        }
                        className={`px-3 py-1.5 rounded-lg text-sm border transition-all ${
                          selectedChapterRange === r.label
                            ? "bg-accent/15 border-accent text-accent"
                            : "bg-surface-2 border-border text-text-muted hover:border-accent/40"
                        }`}
                      >
                        {r.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="text-sm font-medium text-text-secondary mb-2 block flex items-center gap-1">
                    <Star className="w-3.5 h-3.5" />
                    Đánh giá
                  </label>
                  <div className="flex flex-wrap gap-2">
                    {RATINGS.map((r) => (
                      <button
                        key={r}
                        onClick={() => setSelectedRating(r)}
                        className={`px-3 py-1.5 rounded-lg text-sm border transition-all ${
                          selectedRating === r
                            ? "bg-accent/15 border-accent text-accent"
                            : "bg-surface-2 border-border text-text-muted hover:border-accent/40"
                        }`}
                      >
                        {r}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Language + Hide Read */}
              <div className="flex flex-wrap items-center gap-4">
                <div>
                  <label className="text-sm font-medium text-text-secondary mb-2 block">
                    Ngôn ngữ
                  </label>
                  <div className="flex flex-wrap gap-2">
                    {LANGUAGES.map((l) => {
                      const isSelected = selectedLangs.includes(l);
                      return (
                        <button
                          key={l}
                          onClick={() =>
                            setSelectedLangs((prev) =>
                              isSelected
                                ? prev.filter((x) => x !== l)
                                : [...prev, l]
                            )
                          }
                          className={`px-3 py-1.5 rounded-lg text-sm border transition-all ${
                            isSelected
                              ? "bg-accent/15 border-accent text-accent"
                              : "bg-surface-2 border-border text-text-muted hover:border-accent/40"
                          }`}
                        >
                          {l}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <label className="text-sm font-medium text-text-secondary">
                    Ẩn truyện đã đọc
                  </label>
                  <button
                    onClick={() => setHideRead((p) => !p)}
                    className={`relative w-11 h-6 rounded-full transition-colors ${
                      hideRead ? "bg-accent" : "bg-surface-2 border border-border"
                    }`}
                  >
                    <div
                      className={`absolute top-0.5 w-5 h-5 rounded-full bg-white shadow-sm transition-transform ${
                        hideRead ? "translate-x-5.5" : "translate-x-0.5"
                      }`}
                    />
                  </button>
                </div>
              </div>

              {/* Clear filters */}
              <button
                onClick={() => {
                  setSelectedGenres([]);
                  setSelectedStatus("Tất cả");
                  setSelectedChapterRange(null);
                  setSelectedRating("Tất cả");
                  setSelectedLangs(["Tiếng Việt"]);
                  setHideRead(false);
                }}
                className="text-sm text-accent hover:opacity-80 transition-opacity"
              >
                Xóa bộ lọc
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Results */}
      {debouncedQuery || selectedGenres.length > 0 || selectedStatus !== "Tất cả" || selectedChapterRange ? (
        <div>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-bold text-text">
              {filteredNovels.length} kết quả
            </h2>
          </div>

          {isSearchingAPI && filteredNovels.length === 0 ? (
            <div className="text-center py-16">
              <div className="flex items-center justify-center gap-2 mb-3">
                <motion.div className="w-2 h-2 rounded-full bg-accent" animate={{ opacity: [0.3, 1, 0.3] }} transition={{ duration: 1, repeat: Infinity }} />
                <motion.div className="w-2 h-2 rounded-full bg-accent" animate={{ opacity: [0.3, 1, 0.3] }} transition={{ duration: 1, repeat: Infinity, delay: 0.2 }} />
                <motion.div className="w-2 h-2 rounded-full bg-accent" animate={{ opacity: [0.3, 1, 0.3] }} transition={{ duration: 1, repeat: Infinity, delay: 0.4 }} />
              </div>
              <p className="text-sm text-text-secondary">Đang tìm kiếm...</p>
            </div>
          ) : filteredNovels.length === 0 ? (
            <div className="text-center py-16">
              <div className="text-4xl mb-3">🔍</div>
              <h3 className="text-lg font-semibold text-text mb-1">
                Không tìm thấy kết quả
              </h3>
              <p className="text-sm text-text-secondary">
                Thử tìm kiếm với từ khóa khác hoặc điều chỉnh bộ lọc
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {filteredNovels.map((novel) => {
                const progress = Math.round(
                  (novel.chapters_written / novel.total_chapters_planned) * 100
                );
                return (
                  <a
                    key={novel.slug}
                    href={`/truyen/${novel.slug}`}
                    className="flex gap-4 p-4 bg-surface border border-border rounded-xl hover:border-accent/40 transition-all group"
                  >
                    <div className={`w-20 h-28 shrink-0 rounded-lg book-gradient-${(novel.slug.length % 5) + 1} border border-white/10 flex flex-col items-center justify-center p-2 text-center shadow-sm`}>
                      <span className="text-white font-bold text-[10px] leading-tight line-clamp-4 drop-shadow-md">{novel.title}</span>
                    </div>
                    <div className="flex-1 min-w-0">
                      <h3 className="font-semibold text-text group-hover:text-accent transition-colors truncate">
                        {novel.title}
                      </h3>
                      <div className="flex flex-wrap gap-1.5 mt-1.5">
                        {novel.genre.slice(0, 3).map((g) => {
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
                      <div className="flex items-center gap-3 mt-2 text-xs text-text-secondary">
                        <span className="flex items-center gap-1">
                          <BookOpen className="w-3 h-3" />
                          {novel.chapters_written} chương
                        </span>
                        <span>{progress}%</span>
                      </div>
                      <div className="mt-2 h-1 bg-surface-2 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-accent rounded-full"
                          style={{ width: `${progress}%` }}
                        />
                      </div>
                    </div>
                  </a>
                );
              })}
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
}
