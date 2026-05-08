import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { WifiOff, RefreshCw } from "lucide-react";

export default function OfflineBanner() {
  const [isOnline, setIsOnline] = useState(navigator.onLine);

  useEffect(() => {
    const onOnline = () => setIsOnline(true);
    const onOffline = () => setIsOnline(false);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, []);

  return (
    <AnimatePresence>
      {!isOnline && (
        <motion.div
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: "auto", opacity: 1 }}
          exit={{ height: 0, opacity: 0 }}
          className="fixed top-0 left-0 right-0 z-[90] bg-warning/15 border-b border-warning/30"
        >
          <div className="max-w-6xl mx-auto px-4 py-2 flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm text-warning">
              <WifiOff className="w-4 h-4" />
              <span>Mất kết nối Internet. Một số tính năng có thể không hoạt động.</span>
            </div>
            <button
              onClick={() => window.location.reload()}
              className="flex items-center gap-1 text-xs text-warning hover:opacity-80 transition-opacity"
            >
              <RefreshCw className="w-3 h-3" />
              Thử lại
            </button>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
