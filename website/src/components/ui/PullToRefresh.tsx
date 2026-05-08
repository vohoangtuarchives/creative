import { useState, useEffect, useRef, type ReactNode } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { RefreshCw } from "lucide-react";

interface Props {
  children: ReactNode;
  onRefresh: () => void | Promise<void>;
}

export default function PullToRefresh({ children, onRefresh }: Props) {
  const [pulling, setPulling] = useState(false);
  const [distance, setDistance] = useState(0);
  const [refreshing, setRefreshing] = useState(false);
  const startY = useRef(0);
  const isTop = useRef(true);

  useEffect(() => {
    const handleTouchStart = (e: TouchEvent) => {
      isTop.current = window.scrollY <= 0;
      if (isTop.current) {
        startY.current = e.touches[0].clientY;
      }
    };

    const handleTouchMove = (e: TouchEvent) => {
      if (!isTop.current || refreshing) return;
      const y = e.touches[0].clientY;
      const diff = y - startY.current;
      if (diff > 0 && diff < 150) {
        setPulling(true);
        setDistance(diff);
        e.preventDefault();
      }
    };

    const handleTouchEnd = async () => {
      if (!pulling || refreshing) return;
      if (distance > 80) {
        setRefreshing(true);
        setDistance(80);
        await onRefresh();
        setRefreshing(false);
      }
      setPulling(false);
      setDistance(0);
    };

    document.addEventListener("touchstart", handleTouchStart, { passive: true });
    document.addEventListener("touchmove", handleTouchMove, { passive: false });
    document.addEventListener("touchend", handleTouchEnd);

    return () => {
      document.removeEventListener("touchstart", handleTouchStart);
      document.removeEventListener("touchmove", handleTouchMove);
      document.removeEventListener("touchend", handleTouchEnd);
    };
  }, [pulling, distance, refreshing, onRefresh]);

  return (
    <div className="relative">
      <AnimatePresence>
        {pulling && (
          <motion.div
            className="fixed top-0 left-0 right-0 z-50 flex items-center justify-center pointer-events-none"
            style={{ height: distance }}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          >
            <motion.div
              animate={{ rotate: refreshing ? 360 : (distance / 80) * 180 }}
              transition={{ duration: refreshing ? 1 : 0.3, repeat: refreshing ? Infinity : 0 }}
            >
              <RefreshCw className="w-6 h-6 text-accent" />
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
      {children}
    </div>
  );
}
