import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, ChevronRight } from "lucide-react";

const STEPS = [
  {
    target: "#site-header",
    title: "Điều hướng",
    content: "Tìm kiếm, khám phá truyện và quản lý tài khoản ở đây.",
    position: "bottom" as const,
  },
  {
    target: "#reader-content",
    title: "Đọc truyện",
    content: "Chạm giữa màn hình để ẩn/hiện thanh công cụ. Vuốt sang để chuyển chương.",
    position: "top" as const,
  },
  {
    target: ".para-react-btn",
    title: "Tương tác",
    content: "Thả cảm xúc và bình luận theo từng đoạn văn.",
    position: "top" as const,
  },
];

export default function CoachMarks() {
  const [show, setShow] = useState(false);
  const [step, setStep] = useState(0);

  useEffect(() => {
    const seen = localStorage.getItem("ch-coachmarks-seen");
    if (!seen) {
      // Delay to let page render
      const timer = setTimeout(() => setShow(true), 1500);
      return () => clearTimeout(timer);
    }
  }, []);

  const finish = () => {
    localStorage.setItem("ch-coachmarks-seen", "1");
    setShow(false);
  };

  if (!show) return null;

  const current = STEPS[step];

  return (
    <AnimatePresence>
      <motion.div
        className="fixed inset-0 z-[80]"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
      >
        {/* Dark overlay */}
        <div className="absolute inset-0 bg-black/60" onClick={finish} />

        {/* Highlight box */}
        <HighlightBox target={current.target} />

        {/* Tooltip */}
        <Tooltip
          target={current.target}
          position={current.position}
          title={current.title}
          content={current.content}
          step={step}
          total={STEPS.length}
          onNext={() => {
            if (step < STEPS.length - 1) setStep(step + 1);
            else finish();
          }}
          onSkip={finish}
        />
      </motion.div>
    </AnimatePresence>
  );
}

function HighlightBox({ target }: { target: string }) {
  const [rect, setRect] = useState<DOMRect | null>(null);

  useEffect(() => {
    const el = document.querySelector(target);
    if (el) {
      setRect(el.getBoundingClientRect());
      const observer = new ResizeObserver(() => {
        setRect(el.getBoundingClientRect());
      });
      observer.observe(el);
      return () => observer.disconnect();
    }
  }, [target]);

  if (!rect) return null;

  return (
    <div
      className="absolute rounded-xl ring-2 ring-accent shadow-[0_0_0_9999px_rgba(0,0,0,0.6)]"
      style={{
        top: rect.top - 4,
        left: rect.left - 4,
        width: rect.width + 8,
        height: rect.height + 8,
      }}
    />
  );
}

function Tooltip({
  target,
  position,
  title,
  content,
  step,
  total,
  onNext,
  onSkip,
}: {
  target: string;
  position: "top" | "bottom";
  title: string;
  content: string;
  step: number;
  total: number;
  onNext: () => void;
  onSkip: () => void;
}) {
  const [rect, setRect] = useState<DOMRect | null>(null);

  useEffect(() => {
    const el = document.querySelector(target);
    if (el) setRect(el.getBoundingClientRect());
  }, [target]);

  if (!rect) return null;

  const top =
    position === "bottom" ? rect.bottom + 16 : rect.top - 160;

  return (
    <motion.div
      className="absolute left-1/2 -translate-x-1/2 w-72 bg-surface border border-border rounded-2xl p-5 shadow-xl z-[81]"
      style={{ top: Math.max(16, top) }}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
    >
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs text-accent font-medium">
          {step + 1} / {total}
        </span>
        <button onClick={onSkip} className="text-text-muted hover:text-text transition-colors">
          <X className="w-4 h-4" />
        </button>
      </div>
      <h3 className="text-base font-bold text-text mb-1">{title}</h3>
      <p className="text-sm text-text-secondary mb-4">{content}</p>
      <button
        onClick={onNext}
        className="w-full flex items-center justify-center gap-2 py-2.5 bg-accent text-white rounded-xl text-sm font-medium hover:opacity-90 transition-opacity"
      >
        {step < total - 1 ? "Tiếp theo" : "Bắt đầu khám phá"}
        <ChevronRight className="w-4 h-4" />
      </button>
    </motion.div>
  );
}
