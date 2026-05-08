import { useState, useEffect, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, Type, Palette, Zap, Minus, Plus } from "lucide-react";
import { sheetSlideUp } from "../animations";
import {
  loadSettings,
  saveSettings,
  applyTheme,
  applyReaderStyles,
  type ReaderSettingsData,
} from "./readerUtils";

export type { ReaderSettingsData };
export { loadSettings, saveSettings, applyTheme, applyReaderStyles };

const FONT_SIZES = [14, 15, 16, 17, 18, 20, 22, 24];
const LINE_HEIGHTS = [1.4, 1.6, 1.8, 2.0];
const AUTO_SCROLL_SPEEDS = [
  { value: "off", label: "Tắt" },
  { value: "slow", label: "Chậm" },
  { value: "medium", label: "Vừa" },
  { value: "fast", label: "Nhanh" },
] as const;

export default function ReaderSettings() {
  const [isOpen, setIsOpen] = useState(false);
  const [settings, setSettings] = useState<ReaderSettingsData>(loadSettings);

  useEffect(() => {
    const handleOpen = () => setIsOpen(true);
    window.addEventListener("reader-open-settings", handleOpen);
    return () => window.removeEventListener("reader-open-settings", handleOpen);
  }, []);

  useEffect(() => {
    applyTheme(settings.theme);
    window.dispatchEvent(new CustomEvent("reader-settings-change", { detail: settings }));
  }, [settings]);

  const update = useCallback(
    (patch: Partial<ReaderSettingsData>) => {
      setSettings((prev) => {
        const next = { ...prev, ...patch };
        saveSettings(next);
        return next;
      });
    },
    [setSettings]
  );

  const onClose = () => setIsOpen(false);

  const currentSizeIndex = FONT_SIZES.indexOf(settings.fontSize);

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          {/* Backdrop */}
          <motion.div
            className="fixed inset-0 bg-black/60 backdrop-blur-sm z-[60]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
          />
          {/* Sheet */}
          <motion.div
            className="fixed bottom-0 left-0 right-0 z-[70] bg-surface border-t border-border rounded-t-2xl max-h-[85vh] overflow-y-auto"
            variants={sheetSlideUp}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <div className="max-w-lg mx-auto px-5 py-6">
              {/* Header */}
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-lg font-semibold text-text flex items-center gap-2">
                  <Palette className="w-5 h-5 text-accent" />
                  Cài đặt đọc truyện
                </h2>
                <button
                  onClick={onClose}
                  className="w-8 h-8 rounded-full bg-surface-2 flex items-center justify-center text-text-muted hover:text-text transition-colors"
                  aria-label="Đóng"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {/* Font Family */}
              <div className="mb-6">
                <label className="text-sm font-medium text-text-secondary mb-3 flex items-center gap-1.5">
                  <Type className="w-4 h-4" />
                  Font chữ
                </label>
                <div className="grid grid-cols-2 gap-2">
                  {(["Lora", "Merriweather", "Be Vietnam Pro", "System"] as const).map(
                    (font) => (
                      <button
                        key={font}
                        onClick={() => update({ fontFamily: font })}
                        className={`px-3 py-2.5 rounded-xl text-sm font-medium border transition-all ${
                          settings.fontFamily === font
                            ? "bg-accent/15 border-accent text-accent"
                            : "bg-surface-2 border-border text-text-muted hover:border-accent/40"
                        }`}
                      >
                        {font === "Be Vietnam Pro" ? "Be Vietnam" : font}
                      </button>
                    )
                  )}
                </div>
              </div>

              {/* Font Size */}
              <div className="mb-6">
                <label className="text-sm font-medium text-text-secondary mb-3 flex items-center justify-between">
                  <span className="flex items-center gap-1.5">
                    <Type className="w-4 h-4" />
                    Cỡ chữ
                  </span>
                  <span className="text-accent font-semibold">{settings.fontSize}px</span>
                </label>
                <div className="flex items-center gap-3">
                  <button
                    onClick={() => {
                      const idx = Math.max(0, currentSizeIndex - 1);
                      update({ fontSize: FONT_SIZES[idx] });
                    }}
                    disabled={currentSizeIndex <= 0}
                    className="w-10 h-10 rounded-xl bg-surface-2 border border-border flex items-center justify-center text-text-muted hover:text-accent hover:border-accent disabled:opacity-30 transition-colors"
                    aria-label="Giảm cỡ chữ"
                  >
                    <Minus className="w-4 h-4" />
                  </button>
                  <div className="flex-1 flex items-center gap-1">
                    {FONT_SIZES.map((size) => (
                      <button
                        key={size}
                        onClick={() => update({ fontSize: size })}
                        className={`flex-1 h-2 rounded-full transition-all ${
                          size === settings.fontSize
                            ? "bg-accent scale-y-150"
                            : size < settings.fontSize
                            ? "bg-accent/40"
                            : "bg-surface-2"
                        }`}
                        aria-label={`${size}px`}
                      />
                    ))}
                  </div>
                  <button
                    onClick={() => {
                      const idx = Math.min(FONT_SIZES.length - 1, currentSizeIndex + 1);
                      update({ fontSize: FONT_SIZES[idx] });
                    }}
                    disabled={currentSizeIndex >= FONT_SIZES.length - 1}
                    className="w-10 h-10 rounded-xl bg-surface-2 border border-border flex items-center justify-center text-text-muted hover:text-accent hover:border-accent disabled:opacity-30 transition-colors"
                    aria-label="Tăng cỡ chữ"
                  >
                    <Plus className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {/* Line Height */}
              <div className="mb-6">
                <label className="text-sm font-medium text-text-secondary mb-3">
                  Giãn dòng
                </label>
                <div className="flex gap-2">
                  {LINE_HEIGHTS.map((lh) => (
                    <button
                      key={lh}
                      onClick={() => update({ lineHeight: lh })}
                      className={`flex-1 px-3 py-2 rounded-xl text-sm font-medium border transition-all ${
                        settings.lineHeight === lh
                          ? "bg-accent/15 border-accent text-accent"
                          : "bg-surface-2 border-border text-text-muted hover:border-accent/40"
                      }`}
                    >
                      {lh}
                    </button>
                  ))}
                </div>
              </div>

              {/* Theme */}
              <div className="mb-6">
                <label className="text-sm font-medium text-text-secondary mb-3">
                  Giao diện
                </label>
                <div className="grid grid-cols-4 gap-2">
                  {([
                    { value: "dark", label: "Tối", bg: "#0D0D1A", text: "#F0F0F5" },
                    { value: "light", label: "Sáng", bg: "#fafafa", text: "#18181b" },
                    { value: "sepia", label: "Sepia", bg: "#f4ecd8", text: "#5b4636" },
                    { value: "night", label: "Đen", bg: "#000000", text: "#888888" },
                  ] as const).map((t) => (
                    <button
                      key={t.value}
                      onClick={() => update({ theme: t.value })}
                      className={`flex flex-col items-center gap-1.5 p-3 rounded-xl border transition-all ${
                        settings.theme === t.value
                          ? "border-accent ring-2 ring-accent/20"
                          : "border-border hover:border-accent/40"
                      }`}
                    >
                      <div
                        className="w-8 h-8 rounded-full border border-black/10"
                        style={{ backgroundColor: t.bg }}
                      />
                      <span
                        className={`text-xs font-medium ${
                          settings.theme === t.value ? "text-accent" : "text-text-muted"
                        }`}
                      >
                        {t.label}
                      </span>
                    </button>
                  ))}
                </div>
              </div>

              {/* Auto Scroll */}
              <div>
                <label className="text-sm font-medium text-text-secondary mb-3 flex items-center gap-1.5">
                  <Zap className="w-4 h-4" />
                  Tự động cuộn
                </label>
                <div className="flex gap-2">
                  {AUTO_SCROLL_SPEEDS.map((s) => (
                    <button
                      key={s.value}
                      onClick={() =>
                        update({ autoScroll: s.value as ReaderSettingsData["autoScroll"] })
                      }
                      className={`flex-1 px-3 py-2 rounded-xl text-sm font-medium border transition-all ${
                        settings.autoScroll === s.value
                          ? "bg-accent/15 border-accent text-accent"
                          : "bg-surface-2 border-border text-text-muted hover:border-accent/40"
                      }`}
                    >
                      {s.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Focus Mode */}
              <div className="flex items-center justify-between p-3 bg-surface-2 rounded-xl border border-border">
                <div>
                  <span className="text-sm font-medium text-text">Chế độ tập trung</span>
                  <p className="text-xs text-text-secondary">Ẩn tất cả UI, chỉ hiện nội dung</p>
                </div>
                <button
                  onClick={() => update({ focusMode: !settings.focusMode })}
                  className={`relative w-11 h-6 rounded-full transition-colors ${
                    settings.focusMode ? "bg-accent" : "bg-surface-2 border border-border"
                  }`}
                >
                  <div
                    className={`absolute top-0.5 w-5 h-5 rounded-full bg-white shadow-sm transition-transform ${
                      settings.focusMode ? "translate-x-5.5" : "translate-x-0.5"
                    }`}
                  />
                </button>
              </div>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
