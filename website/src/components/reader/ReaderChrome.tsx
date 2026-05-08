import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  ChevronLeft,
  ChevronRight,
  Settings,
  List,
  MessageCircle,
  BookOpen,
  Volume2,
  VolumeX,
  Flag,
} from "lucide-react";

interface Chapter {
  chapter_number: number;
  title: string;
}

interface Props {
  novelTitle: string;
  novelSlug: string;
  chapterNumber: number;
  chapters: Chapter[];
  prevCh?: Chapter;
  nextCh?: Chapter;
}

export default function ReaderChrome({
  novelTitle,
  novelSlug,
  chapterNumber,
  chapters,
  prevCh,
  nextCh,
}: Props) {
  const [showChrome, setShowChrome] = useState(true);
  const [showChapterList, setShowChapterList] = useState(false);
  const [readingProgress, setReadingProgress] = useState(0);
  const [focusMode, setFocusMode] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [showFeedback, setShowFeedback] = useState(false);

  // Calculate reading progress
  useEffect(() => {
    const handleScroll = () => {
      const scrollTop = window.scrollY;
      const docHeight = document.documentElement.scrollHeight - window.innerHeight;
      const pct = docHeight > 0 ? Math.round((scrollTop / docHeight) * 100) : 0;
      setReadingProgress(pct);
    };
    window.addEventListener("scroll", handleScroll, { passive: true });
    return () => window.removeEventListener("scroll", handleScroll);
  }, []);

  // Listen for focus mode from settings
  useEffect(() => {
    const checkFocusMode = () => {
      try {
        const raw = localStorage.getItem("creative-house-reader-settings");
        if (raw) {
          const s = JSON.parse(raw);
          setFocusMode(!!s.focusMode);
        }
      } catch {}
    };
    checkFocusMode();
    const interval = setInterval(checkFocusMode, 1000);
    return () => clearInterval(interval);
  }, []);

  // Text-to-speech
  const toggleTTS = () => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      if (isSpeaking) {
        window.speechSynthesis.cancel();
        setIsSpeaking(false);
      } else {
        const content = document.getElementById("reader-content")?.innerText || "";
        const utterance = new SpeechSynthesisUtterance(content);
        utterance.lang = "vi-VN";
        utterance.rate = 1.0;
        utterance.onend = () => setIsSpeaking(false);
        utterance.onerror = () => setIsSpeaking(false);
        window.speechSynthesis.speak(utterance);
        setIsSpeaking(true);
      }
    }
  };

  // Tap center to toggle chrome
  useEffect(() => {
    const handleTap = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      // Ignore clicks on interactive elements
      if (
        target.closest("a") ||
        target.closest("button") ||
        target.closest("[role='button']") ||
        target.closest("input") ||
        target.closest("textarea") ||
        target.closest(".giscus")
      ) {
        return;
      }
      const centerX = window.innerWidth / 2;
      const centerY = window.innerHeight / 2;
      const inCenter =
        Math.abs(e.clientX - centerX) < window.innerWidth * 0.25 &&
        Math.abs(e.clientY - centerY) < window.innerHeight * 0.25;
      if (inCenter) {
        setShowChrome((prev) => !prev);
      }
    };
    document.addEventListener("click", handleTap);
    return () => document.removeEventListener("click", handleTap);
  }, []);

  // Keyboard navigation + shortcuts
  const [showShortcuts, setShowShortcuts] = useState(false);
  
  useEffect(() => {
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "?" && !e.ctrlKey && !e.metaKey && !e.altKey) {
        setShowShortcuts((prev) => !prev);
        return;
      }
      if (e.key === "Escape") {
        setShowShortcuts(false);
        return;
      }
      if (e.key === "ArrowLeft" && prevCh) {
        window.location.href = `/truyen/${novelSlug}/chuong/${prevCh.chapter_number}`;
      }
      if (e.key === "ArrowRight" && nextCh) {
        window.location.href = `/truyen/${novelSlug}/chuong/${nextCh.chapter_number}`;
      }
    };
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [prevCh, nextCh, novelSlug]);

  return (
    <>
      {/* Progress bar */}
      {!focusMode && (
        <div className="fixed top-0 left-0 right-0 h-[2px] bg-transparent z-[55]">
          <motion.div
            className="h-full bg-accent"
            style={{ width: `${readingProgress}%` }}
            transition={{ duration: 0.1 }}
          />
        </div>
      )}

      {/* Top Bar */}
      <AnimatePresence>
        {showChrome && !focusMode && (
          <motion.div
            className="fixed top-0 left-0 right-0 z-50 bg-bg/90 backdrop-blur-md border-b border-border"
            initial={{ y: -60 }}
            animate={{ y: 0 }}
            exit={{ y: -60 }}
            transition={{ duration: 0.28, ease: "easeOut" }}
          >
            <div className="max-w-5xl mx-auto px-4 h-14 flex items-center justify-between">
              <a
                href={`/truyen/${novelSlug}`}
                className="flex items-center gap-2 text-sm text-text-muted hover:text-accent transition-colors min-w-0"
              >
                <ChevronLeft className="w-4 h-4 shrink-0" />
                <span className="truncate max-w-[120px] md:max-w-xs">{novelTitle}</span>
              </a>

              <div className="flex items-center gap-1 text-sm text-text-muted">
                <BookOpen className="w-3.5 h-3.5" />
                <span className="font-medium text-text">{chapterNumber}</span>
                <span className="mx-1">•</span>
                <span>{readingProgress}%</span>
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={toggleTTS}
                  className={`w-9 h-9 rounded-lg bg-surface-2 border border-border flex items-center justify-center transition-colors ${
                    isSpeaking ? "text-accent border-accent" : "text-text-muted hover:text-accent hover:border-accent"
                  }`}
                  aria-label={isSpeaking ? "Dừng đọc" : "Đọc aloud"}
                >
                  {isSpeaking ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
                </button>
                <button
                  onClick={() => window.dispatchEvent(new CustomEvent("reader-open-settings"))}
                  className="w-9 h-9 rounded-lg bg-surface-2 border border-border flex items-center justify-center text-text-muted hover:text-accent hover:border-accent transition-colors"
                  aria-label="Cài đặt đọc truyện"
                >
                  <Settings className="w-4 h-4" />
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Bottom Bar */}
      <AnimatePresence>
        {showChrome && !focusMode && (
          <motion.div
            className="fixed bottom-0 left-0 right-0 z-50 bg-bg/90 backdrop-blur-md border-t border-border"
            initial={{ y: 80 }}
            animate={{ y: 0 }}
            exit={{ y: 80 }}
            transition={{ duration: 0.28, ease: "easeOut" }}
          >
            <div className="max-w-5xl mx-auto px-4 h-16 flex items-center justify-between gap-2">
              {/* Prev */}
              {prevCh ? (
                <a
                  href={`/truyen/${novelSlug}/chuong/${prevCh.chapter_number}`}
                  className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-surface-2 border border-border text-text-muted hover:text-accent hover:border-accent transition-colors text-sm"
                >
                  <ChevronLeft className="w-4 h-4" />
                  <span className="hidden sm:inline">Trước</span>
                </a>
              ) : (
                <div className="w-16" />
              )}

              {/* Center actions */}
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setShowChapterList(true)}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-surface-2 border border-border text-text-muted hover:text-accent hover:border-accent transition-colors text-sm font-medium"
                >
                  <List className="w-4 h-4" />
                  <span className="hidden sm:inline">Mục lục</span>
                </button>
                <a
                  href="#comments"
                  className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-surface-2 border border-border text-text-muted hover:text-accent hover:border-accent transition-colors text-sm font-medium"
                >
                  <MessageCircle className="w-4 h-4" />
                  <span className="hidden sm:inline">Bình luận</span>
                </a>
                <button
                  onClick={() => setShowFeedback(true)}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-surface-2 border border-border text-text-muted hover:text-accent hover:border-accent transition-colors text-sm font-medium"
                >
                  <Flag className="w-4 h-4" />
                  <span className="hidden sm:inline">Báo cáo</span>
                </button>
              </div>

              {/* Next */}
              {nextCh ? (
                <a
                  href={`/truyen/${novelSlug}/chuong/${nextCh.chapter_number}`}
                  className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-accent text-white hover:opacity-90 transition-opacity text-sm font-medium shadow-lg shadow-accent/20"
                >
                  <span className="hidden sm:inline">Sau</span>
                  <ChevronRight className="w-4 h-4" />
                </a>
              ) : (
                <div className="w-16" />
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Chapter List Modal */}
      <AnimatePresence>
        {showChapterList && (
          <>
            <motion.div
              className="fixed inset-0 bg-black/60 backdrop-blur-sm z-[60]"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setShowChapterList(false)}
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
                  <h3 className="text-base font-semibold text-text">Danh sách chương</h3>
                  <button
                    onClick={() => setShowChapterList(false)}
                    className="text-sm text-text-muted hover:text-text transition-colors"
                  >
                    Đóng
                  </button>
                </div>
                <p className="text-xs text-text-secondary mt-1">
                  {chapters.length} chương
                </p>
              </div>
              <div className="flex-1 overflow-y-auto px-2 py-2">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-1">
                  {chapters.map((ch) => (
                    <a
                      key={ch.chapter_number}
                      href={`/truyen/${novelSlug}/chuong/${ch.chapter_number}`}
                      className={`flex items-center gap-3 px-3 py-2.5 rounded-xl transition-colors text-sm ${
                        ch.chapter_number === chapterNumber
                          ? "bg-accent/15 text-accent font-medium"
                          : "text-text-muted hover:bg-surface-2 hover:text-text"
                      }`}
                    >
                      <span className="w-8 text-xs text-text-secondary text-right shrink-0">
                        {ch.chapter_number}
                      </span>
                      <span className="truncate">{ch.title}</span>
                    </a>
                  ))}
                </div>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>

      {/* Tap hint overlay (shows briefly on first visit) */}
      <TapHint />

      {/* Keyboard Shortcuts Modal */}
      <ShortcutsModal isOpen={showShortcuts} onClose={() => setShowShortcuts(false)} />

      {/* Feedback Modal */}
      <FeedbackModal
        isOpen={showFeedback}
        onClose={() => setShowFeedback(false)}
        novelSlug={novelSlug}
        chapterNumber={chapterNumber}
      />
    </>
  );
}

function FeedbackModal({ isOpen, onClose, novelSlug, chapterNumber }: { isOpen: boolean; onClose: () => void; novelSlug: string; chapterNumber: number }) {
  const [reason, setReason] = useState("");
  const [submitted, setSubmitted] = useState(false);

  const submit = () => {
    if (!reason.trim()) return;
    // In production, send to API
    // Feedback submitted
    setSubmitted(true);
    setTimeout(() => {
      setSubmitted(false);
      setReason("");
      onClose();
    }, 2000);
  };

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          <motion.div
            className="fixed inset-0 bg-black/50 backdrop-blur-sm z-[80]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
          />
          <motion.div
            className="fixed bottom-0 left-0 right-0 z-[90] bg-surface border-t border-border rounded-t-2xl max-h-[60vh] flex flex-col"
            initial={{ y: "100%" }}
            animate={{ y: 0 }}
            exit={{ y: "100%" }}
            transition={{ type: "spring", damping: 25, stiffness: 300 }}
          >
            <div className="px-5 pt-5 pb-3 border-b border-border shrink-0">
              <div className="flex items-center justify-between">
                <h3 className="text-base font-semibold text-text">🚩 Báo cáo vấn đề</h3>
                <button onClick={onClose} className="text-sm text-text-muted hover:text-text transition-colors">
                  Đóng
                </button>
              </div>
            </div>
            <div className="flex-1 overflow-y-auto px-5 py-4">
              {submitted ? (
                <div className="text-center py-8">
                  <div className="text-4xl mb-3">✅</div>
                  <p className="text-sm text-text-secondary">Cảm ơn bạn đã báo cáo!</p>
                </div>
              ) : (
                <>
                  <p className="text-sm text-text-secondary mb-3">
                    Báo cáo vấn đề với chương {chapterNumber} của truyện này:
                  </p>
                  <div className="space-y-2 mb-4">
                    {["Lỗi chính tả", "Nội dung không phù hợp", "Lỗi định dạng", "Vấn đề khác"].map((r) => (
                      <button
                        key={r}
                        onClick={() => setReason(r)}
                        className={`w-full text-left px-4 py-2.5 rounded-xl text-sm border transition-all ${
                          reason === r
                            ? "bg-accent/15 border-accent text-accent"
                            : "bg-surface-2 border-border text-text-muted hover:border-accent/40"
                        }`}
                      >
                        {r}
                      </button>
                    ))}
                  </div>
                  <button
                    onClick={submit}
                    disabled={!reason}
                    className="w-full py-3 bg-accent text-white rounded-xl text-sm font-medium hover:opacity-90 transition-opacity disabled:opacity-30"
                  >
                    Gửi báo cáo
                  </button>
                </>
              )}
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}

function ShortcutsModal({ isOpen, onClose }: { isOpen: boolean; onClose: () => void }) {
  const shortcuts = [
    { key: "← / →", action: "Chương trước / sau" },
    { key: "?", action: "Hiện/ẩn phím tắt" },
    { key: "Esc", action: "Đóng modal" },
    { key: "Tap giữa", action: "Ẩn/hiện thanh công cụ" },
  ];

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          <motion.div
            className="fixed inset-0 bg-black/50 backdrop-blur-sm z-[80]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
          />
          <motion.div
            className="fixed top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-[90] bg-surface border border-border rounded-2xl shadow-xl p-6 w-80"
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.9 }}
          >
            <h3 className="text-base font-semibold text-text mb-4">⌨️ Phím tắt</h3>
            <div className="space-y-2">
              {shortcuts.map((s) => (
                <div key={s.key} className="flex items-center justify-between py-1.5">
                  <kbd className="px-2 py-1 bg-surface-2 border border-border rounded-lg text-xs font-mono text-text">
                    {s.key}
                  </kbd>
                  <span className="text-sm text-text-secondary">{s.action}</span>
                </div>
              ))}
            </div>
            <button
              onClick={onClose}
              className="mt-4 w-full py-2 bg-accent text-white rounded-xl text-sm font-medium hover:opacity-90 transition-opacity"
            >
              Đóng
            </button>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}

function TapHint() {
  const [show, setShow] = useState(false);

  useEffect(() => {
    const seen = localStorage.getItem("ch-reader-hint-shown");
    if (!seen) {
      setShow(true);
      const timer = setTimeout(() => {
        setShow(false);
        localStorage.setItem("ch-reader-hint-shown", "1");
      }, 4000);
      return () => clearTimeout(timer);
    }
  }, []);

  return (
    <AnimatePresence>
      {show && (
        <motion.div
          className="fixed inset-0 z-[45] flex items-center justify-center pointer-events-none"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
        >
          <motion.div
            className="bg-surface-card/90 backdrop-blur-md border border-border rounded-2xl px-6 py-4 text-center"
            initial={{ scale: 0.9 }}
            animate={{ scale: 1 }}
            exit={{ scale: 0.9 }}
          >
            <p className="text-sm text-text">Chạm giữa màn hình để ẩn/hiện thanh công cụ</p>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
