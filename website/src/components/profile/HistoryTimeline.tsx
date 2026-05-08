import { useState, useEffect, useMemo } from "react";
import { Clock, BookOpen, ChevronRight } from "lucide-react";
import { getReaderHistory } from "../../lib/apiClient";

interface Novel {
  slug: string;
  title: string;
}

interface HistoryItem {
  novelSlug: string;
  novelTitle: string;
  chapterNumber: number;
  chapterTitle: string;
  timestamp: string;
}

export default function HistoryTimeline({ novels }: { novels: Novel[] }) {
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getReaderHistory(100)
      .then((data) => {
        const items: HistoryItem[] = (data.history || []).map((h: any) => ({
          novelSlug: h.novel_slug,
          novelTitle: h.novel_title,
          chapterNumber: h.chapter_number,
          chapterTitle: `Chương ${h.chapter_number}`,
          timestamp: h.timestamp,
        }));
        if (items.length > 0) {
          setHistory(items);
        } else {
          try {
            const raw = localStorage.getItem("ch-history");
            if (raw) setHistory(JSON.parse(raw));
          } catch {}
        }
        setLoading(false);
      })
      .catch(() => {
        try {
          const raw = localStorage.getItem("ch-history");
          if (raw) setHistory(JSON.parse(raw));
        } catch {}
        setLoading(false);
      });
  }, []);

  const grouped = useMemo(() => {
    const groups: Record<string, HistoryItem[]> = {};
    for (const item of history) {
      const date = item.timestamp.split("T")[0];
      if (!groups[date]) groups[date] = [];
      groups[date].push(item);
    }
    return Object.entries(groups)
      .sort(([a], [b]) => b.localeCompare(a))
      .slice(0, 30);
  }, [history]);

  const formatDate = (dateStr: string) => {
    const d = new Date(dateStr);
    const today = new Date().toISOString().split("T")[0];
    const yesterday = new Date(Date.now() - 86400000).toISOString().split("T")[0];

    if (dateStr === today) return "Hôm nay";
    if (dateStr === yesterday) return "Hôm qua";
    return d.toLocaleDateString("vi-VN", {
      weekday: "long",
      year: "numeric",
      month: "long",
      day: "numeric",
    });
  };

  if (loading) {
    return (
      <div className="space-y-4 animate-pulse">
        {[1, 2, 3].map((i) => (
          <div key={i} className="h-16 bg-surface-2 rounded-xl" />
        ))}
      </div>
    );
  }

  if (history.length === 0) {
    return (
      <div className="text-center py-16">
        <div className="w-12 h-12 mx-auto mb-3 rounded-full bg-accent/10 flex items-center justify-center"><Clock className="w-6 h-6 text-accent" /></div>
        <h3 className="text-lg font-semibold text-text mb-1">Chưa có lịch sử</h3>
        <p className="text-sm text-text-secondary">
          Lịch sử đọc truyện sẽ được ghi lại tự động
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {grouped.map(([date, items]) => (
        <div key={date}>
          <div className="flex items-center gap-2 mb-3">
            <Clock className="w-4 h-4 text-accent" />
            <h3 className="text-sm font-semibold text-text">{formatDate(date)}</h3>
            <span className="text-xs text-text-secondary">({items.length} chương)</span>
          </div>
          <div className="space-y-2 pl-6 border-l-2 border-border">
            {items.map((item, i) => (
              <a
                key={`${item.novelSlug}-${item.chapterNumber}-${i}`}
                href={`/truyen/${item.novelSlug}/chuong/${item.chapterNumber}`}
                className="flex items-center gap-3 p-3 bg-surface border border-border rounded-xl hover:border-accent/40 transition-all group"
              >
                <div className="w-8 h-8 rounded-lg bg-accent/10 flex items-center justify-center text-accent text-sm shrink-0">
                  <BookOpen className="w-4 h-4" />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-text group-hover:text-accent transition-colors truncate">
                    {item.chapterTitle}
                  </p>
                  <p className="text-xs text-text-secondary">{item.novelTitle}</p>
                </div>
                <ChevronRight className="w-4 h-4 text-text-muted group-hover:text-accent transition-colors shrink-0" />
              </a>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
