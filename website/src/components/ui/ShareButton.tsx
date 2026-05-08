import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Share2, Link, Check } from "lucide-react";

interface Props {
  title: string;
  url: string;
}

export default function ShareButton({ title, url }: Props) {
  const [copied, setCopied] = useState(false);
  const [showMenu, setShowMenu] = useState(false);

  const fullUrl = typeof window !== "undefined" ? window.location.origin + url : url;

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(fullUrl);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback
      const input = document.createElement("input");
      input.value = fullUrl;
      document.body.appendChild(input);
      input.select();
      document.execCommand("copy");
      document.body.removeChild(input);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
    setShowMenu(false);
  };

  const shareNative = async () => {
    if (navigator.share) {
      try {
        await navigator.share({ title, url: fullUrl });
        setShowMenu(false);
        return;
      } catch {}
    }
    copyLink();
  };

  return (
    <div className="relative">
      <button
        onClick={() => setShowMenu(!showMenu)}
        className="flex items-center gap-1.5 text-text-muted hover:text-accent transition-colors"
        aria-label="Chia sẻ"
      >
        <Share2 className="w-4 h-4" />
        <span className="text-sm hidden sm:inline">Chia sẻ</span>
      </button>

      <AnimatePresence>
        {showMenu && (
          <>
            <div className="fixed inset-0 z-40" onClick={() => setShowMenu(false)} />
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 5 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 5 }}
              className="absolute right-0 top-8 z-50 w-56 bg-surface border border-border rounded-xl shadow-xl p-2"
            >
              <button
                onClick={shareNative}
                className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-sm text-text hover:bg-surface-2 transition-colors"
              >
                <Share2 className="w-4 h-4 text-text-muted" />
                Chia sẻ...
              </button>
              <button
                onClick={copyLink}
                className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-sm text-text hover:bg-surface-2 transition-colors"
              >
                {copied ? (
                  <>
                    <Check className="w-4 h-4 text-success" />
                    Đã sao chép!
                  </>
                ) : (
                  <>
                    <Link className="w-4 h-4 text-text-muted" />
                    Sao chép liên kết
                  </>
                )}
              </button>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}
