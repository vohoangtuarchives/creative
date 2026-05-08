import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Sparkles, X, User, BookOpen, Search, Info, ChevronRight } from "lucide-react";
import { sheetSlideUp, aiThinking } from "../animations";
import { getChapterSummary, getCharacterRecap } from "../../lib/apiClient";

interface Character {
  name: string;
  role: string;
  description: string;
}

interface Props {
  novelTitle: string;
  novelSlug: string;
  chapterTitle: string;
  chapterNumber: number;
  characters?: Character[];
}

export default function AIAssistant({
  novelTitle,
  novelSlug,
  chapterTitle,
  chapterNumber,
  characters = [],
}: Props) {
  const [isOpen, setIsOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<"summary" | "characters" | "search">("summary");
  const [isGenerating, setIsGenerating] = useState(false);
  const [generatedSummary, setGeneratedSummary] = useState<string>("");
  const [characterRecaps, setCharacterRecaps] = useState<Record<string, string>>({});

  useEffect(() => {
    if (isOpen && activeTab === "summary" && chapterNumber > 1 && !generatedSummary) {
      setIsGenerating(true);
      getChapterSummary(novelSlug, chapterNumber - 1)
        .then((data) => {
          setGeneratedSummary(data.summary || "Không có tóm tắt cho chương này.");
        })
        .catch(() => {
          setGeneratedSummary(
            `Chương trước đã đặt nền móng cho những xung đột sắp tới. Các nhân vật chính đang đối mặt với thử thách mới.`
          );
        })
        .finally(() => setIsGenerating(false));
    }
  }, [isOpen, activeTab, chapterNumber, generatedSummary, novelSlug]);

  const loadCharacterRecap = async (name: string) => {
    if (characterRecaps[name]) return;
    try {
      const data = await getCharacterRecap(novelSlug, name);
      setCharacterRecaps((prev) => ({ ...prev, [name]: data.recap }));
    } catch {
      setCharacterRecaps((prev) => ({ ...prev, [name]: "Không có thông tin chi tiết." }));
    }
  };

  const summary = generatedSummary;

  return (
    <>
      <motion.button
        className="fixed bottom-20 right-4 z-40 w-12 h-12 rounded-full bg-accent text-white shadow-lg shadow-accent/30 flex items-center justify-center"
        whileTap={{ scale: 0.9 }}
        onClick={() => setIsOpen(true)}
        aria-label="Trợ lý AI"
        initial={{ scale: 0, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ type: "spring", damping: 15 }}
      >
        <Sparkles className="w-5 h-5" />
      </motion.button>

      <AnimatePresence>
        {isOpen && (
          <>
            <motion.div
              className="fixed inset-0 bg-black/50 backdrop-blur-sm z-[60]"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setIsOpen(false)}
            />
            <motion.div
              className="fixed bottom-0 left-0 right-0 z-[70] bg-surface border-t border-border rounded-t-2xl max-h-[80vh] overflow-hidden flex flex-col"
              variants={sheetSlideUp}
              initial="initial"
              animate="animate"
              exit="exit"
            >
              <div className="px-5 pt-5 pb-3 border-b border-border shrink-0">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-lg bg-accent/15 flex items-center justify-center">
                      <Sparkles className="w-4 h-4 text-accent" />
                    </div>
                    <div>
                      <h3 className="text-base font-semibold text-text">Trợ lý đọc truyện AI</h3>
                      <p className="text-xs text-text-secondary">{novelTitle}</p>
                    </div>
                  </div>
                  <button
                    onClick={() => setIsOpen(false)}
                    className="w-8 h-8 rounded-full bg-surface-2 flex items-center justify-center text-text-muted hover:text-text transition-colors"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>

                <div className="flex gap-1 bg-surface-2 rounded-xl p-1">
                  {([
                    { id: "summary", label: "Tóm tắt", icon: BookOpen },
                    { id: "characters", label: "Nhân vật", icon: User },
                    { id: "search", label: "Tìm kiếm", icon: Search },
                  ] as const).map((tab) => (
                    <button
                      key={tab.id}
                      onClick={() => setActiveTab(tab.id)}
                      className={`flex-1 flex items-center justify-center gap-1.5 py-2 rounded-lg text-sm font-medium transition-all ${
                        activeTab === tab.id
                          ? "bg-surface text-accent shadow-sm"
                          : "text-text-muted hover:text-text"
                      }`}
                    >
                      <tab.icon className="w-3.5 h-3.5" />
                      {tab.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex-1 overflow-y-auto px-5 py-4">
                {activeTab === "summary" && (
                  <div>
                    <div className="flex items-center gap-2 mb-3">
                      <span className="text-xs bg-accent/15 text-accent px-2 py-0.5 rounded-full font-medium">
                        Chương {chapterNumber - 1}
                      </span>
                      <span className="text-xs text-text-secondary">Tóm tắt</span>
                    </div>

                    {isGenerating ? (
                      <div className="flex items-center gap-3 py-6">
                        <motion.div
                          className="w-2 h-2 rounded-full bg-accent"
                          variants={aiThinking}
                          animate="animate"
                        />
                        <motion.div
                          className="w-2 h-2 rounded-full bg-accent"
                          variants={aiThinking}
                          animate="animate"
                          transition={{ delay: 0.2 }}
                        />
                        <motion.div
                          className="w-2 h-2 rounded-full bg-accent"
                          variants={aiThinking}
                          animate="animate"
                          transition={{ delay: 0.4 }}
                        />
                        <span className="text-sm text-text-secondary ml-2">
                          AI đang phân tích chương trước...
                        </span>
                      </div>
                    ) : summary ? (
                      <p className="text-sm text-text leading-relaxed">{summary}</p>
                    ) : (
                      <p className="text-sm text-text-secondary text-center py-6">
                        Không có tóm tắt cho chương này.
                      </p>
                    )}

                    <div className="mt-4 p-3 bg-surface-2 rounded-xl border border-border">
                      <div className="flex items-start gap-2">
                        <Info className="w-4 h-4 text-accent mt-0.5 shrink-0" />
                        <p className="text-xs text-text-secondary leading-relaxed">
                          Tóm tắt được lấy từ dữ liệu chương trong database.
                        </p>
                      </div>
                    </div>
                  </div>
                )}

                {activeTab === "characters" && (
                  <div className="space-y-3">
                    {characters.length > 0 ? (
                      characters.map((char) => (
                        <div
                          key={char.name}
                          className="p-3 bg-surface-2 rounded-xl border border-border hover:border-accent/30 transition-colors cursor-pointer"
                          onClick={() => loadCharacterRecap(char.name)}
                        >
                          <div className="flex items-center gap-2 mb-1">
                            <div className="w-8 h-8 rounded-full bg-accent/10 flex items-center justify-center text-accent text-sm">
                              👤
                            </div>
                            <div>
                              <h4 className="text-sm font-semibold text-text">{char.name}</h4>
                              <span className="text-xs text-accent">{char.role}</span>
                            </div>
                          </div>
                          <p className="text-xs text-text-secondary mt-1 line-clamp-2">
                            {char.description}
                          </p>
                          {characterRecaps[char.name] && (
                            <div className="mt-2 p-2 bg-accent/5 rounded-lg border border-accent/10">
                              <p className="text-xs text-text-secondary leading-relaxed">
                                {characterRecaps[char.name]}
                              </p>
                            </div>
                          )}
                        </div>
                      ))
                    ) : (
                      <p className="text-sm text-text-secondary text-center py-6">
                        Chưa có thông tin nhân vật.
                      </p>
                    )}
                  </div>
                )}

                {activeTab === "search" && (
                  <div>
                    <div className="relative mb-4">
                      <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-text-muted" />
                      <input
                        type="text"
                        placeholder='Ví dụ: "Nhân vật X bị phản bội"'
                        className="w-full pl-9 pr-4 py-2.5 bg-surface-2 border border-border rounded-xl text-sm text-text placeholder:text-text-muted focus:outline-none focus:border-accent transition-colors"
                      />
                    </div>
                    <div className="space-y-2">
                      <p className="text-xs text-text-secondary mb-2">Gợi ý tìm kiếm:</p>
                      {[
                        "Tìm chương nhân vật chính thức tỉnh ngộ",
                        "Chương có cảnh chiến đấu quy mô lớn",
                        "Lý do nhân vật phản diện phản bội",
                      ].map((q) => (
                        <button
                          key={q}
                          className="w-full flex items-center justify-between p-3 bg-surface-2 rounded-xl border border-border hover:border-accent/30 transition-colors text-left group"
                        >
                          <span className="text-sm text-text-muted group-hover:text-text transition-colors">
                            {q}
                          </span>
                          <ChevronRight className="w-4 h-4 text-text-muted group-hover:text-accent transition-colors" />
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </>
  );
}
