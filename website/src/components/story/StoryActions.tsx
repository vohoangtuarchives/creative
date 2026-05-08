import { useState, useEffect, useMemo } from "react";
import { motion } from "framer-motion";
import { BookOpen, BookmarkPlus, BookmarkCheck, Play, Clock } from "lucide-react";
import { addBookmark, removeBookmark, getBookmarks, getReadingProgress } from "../../lib/apiClient";

interface Props {
  novelSlug: string;
  totalChapters: number;
}

export default function StoryActions({ novelSlug, totalChapters }: Props) {
  const [inLibrary, setInLibrary] = useState(false);
  const [lastRead, setLastRead] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Check API first, fallback to localStorage
    getBookmarks()
      .then((data) => {
        const found = data.bookmarks?.find((b: any) => b.novel?.slug === novelSlug);
        if (found) {
          setInLibrary(true);
        }
        setLoading(false);
      })
      .catch(() => {
        // Fallback localStorage
        try {
          const lib = JSON.parse(localStorage.getItem("ch-library") || "[]");
          setInLibrary(lib.includes(novelSlug));
        } catch {}
        setLoading(false);
      });

    getReadingProgress(novelSlug)
      .then((data) => {
        const chapters = data.chapters_read || [];
        if (chapters.length > 0) {
          setLastRead(Math.max(...chapters));
        }
      })
      .catch(() => {
        // Fallback
        try {
          const read = JSON.parse(localStorage.getItem(`ch-read-${novelSlug}`) || "[]");
          if (read.length > 0) setLastRead(Math.max(...read));
        } catch {}
      });
  }, [novelSlug]);

  const toggleLibrary = async () => {
    if (inLibrary) {
      try {
        await removeBookmark(novelSlug);
      } catch {}
      setInLibrary(false);
      // Sync localStorage
      try {
        const lib = new Set(JSON.parse(localStorage.getItem("ch-library") || "[]"));
        lib.delete(novelSlug);
        localStorage.setItem("ch-library", JSON.stringify([...lib]));
      } catch {}
    } else {
      try {
        await addBookmark(novelSlug, "reading");
      } catch {}
      setInLibrary(true);
      try {
        const lib = new Set(JSON.parse(localStorage.getItem("ch-library") || "[]"));
        lib.add(novelSlug);
        localStorage.setItem("ch-library", JSON.stringify([...lib]));
      } catch {}
    }
  };

  const continueChapter = lastRead && lastRead < totalChapters ? lastRead + 1 : lastRead;

  if (loading) {
    return (
      <div className="flex flex-col sm:flex-row gap-3 animate-pulse">
        <div className="flex-1 h-12 bg-surface-2 rounded-xl" />
        <div className="h-12 w-32 bg-surface-2 rounded-xl" />
      </div>
    );
  }

  return (
    <div className="flex flex-col sm:flex-row gap-3">
      {continueChapter ? (
        <a
          href={`/truyen/${novelSlug}/chuong/${continueChapter}`}
          className="flex-1 flex items-center justify-center gap-2 px-6 py-3 bg-accent text-white rounded-xl font-medium hover:opacity-90 transition-opacity shadow-lg shadow-accent/25"
        >
          <Play className="w-5 h-5" />
          <span>Tiếp tục đọc chương {continueChapter}</span>
        </a>
      ) : (
        <a
          href={`/truyen/${novelSlug}/chuong/1`}
          className="flex-1 flex items-center justify-center gap-2 px-6 py-3 bg-accent text-white rounded-xl font-medium hover:opacity-90 transition-opacity shadow-lg shadow-accent/25"
        >
          <BookOpen className="w-5 h-5" />
          <span>Đọc từ đầu</span>
        </a>
      )}

      {continueChapter && (
        <a
          href={`/truyen/${novelSlug}/chuong/1`}
          className="flex items-center justify-center gap-2 px-5 py-3 bg-surface-2 border border-border text-text rounded-xl font-medium hover:border-accent transition-colors"
        >
          <Clock className="w-4 h-4" />
          <span className="hidden sm:inline">Từ đầu</span>
        </a>
      )}

      <motion.button
        onClick={toggleLibrary}
        className={`flex items-center justify-center gap-2 px-5 py-3 rounded-xl font-medium border transition-colors ${
          inLibrary
            ? "bg-success/10 border-success text-success"
            : "bg-surface-2 border-border text-text hover:border-accent"
        }`}
        whileTap={{ scale: 0.97 }}
      >
        {inLibrary ? <BookmarkCheck className="w-5 h-5" /> : <BookmarkPlus className="w-5 h-5" />}
        <span className="hidden sm:inline">{inLibrary ? "Đã lưu" : "Thêm vào thư viện"}</span>
      </motion.button>
    </div>
  );
}
