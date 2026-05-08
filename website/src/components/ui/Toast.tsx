import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, AlertCircle, WifiOff, RefreshCw } from "lucide-react";

interface Toast {
  id: string;
  message: string;
  type: "error" | "offline" | "success";
  action?: () => void;
  actionLabel?: string;
}

let toastListeners: Array<(toasts: Toast[]) => void> = [];
let toasts: Toast[] = [];

function notifyListeners() {
  toastListeners.forEach((fn) => fn([...toasts]));
}

export function showToast(
  message: string,
  type: Toast["type"] = "error",
  action?: () => void,
  actionLabel?: string
) {
  const id = Date.now().toString();
  toasts = [...toasts, { id, message, type, action, actionLabel }];
  notifyListeners();
  setTimeout(() => {
    toasts = toasts.filter((t) => t.id !== id);
    notifyListeners();
  }, 5000);
}

export function showError(message: string, retry?: () => void) {
  showToast(message, "error", retry, "Thử lại");
}

export function showOffline() {
  showToast("Mất kết nối Internet", "offline");
}

export function showSuccess(message: string) {
  showToast(message, "success");
}

export default function ToastContainer() {
  const [items, setItems] = useState<Toast[]>([]);

  useEffect(() => {
    const listener = (t: Toast[]) => setItems(t);
    toastListeners.push(listener);
    return () => {
      toastListeners = toastListeners.filter((l) => l !== listener);
    };
  }, []);

  return (
    <div className="fixed top-16 left-0 right-0 z-[100] flex flex-col items-center gap-2 px-4 pointer-events-none">
      <AnimatePresence>
        {items.map((toast) => (
          <motion.div
            key={toast.id}
            initial={{ opacity: 0, y: -20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -20, scale: 0.95 }}
            className={`pointer-events-auto flex items-center gap-3 px-4 py-3 rounded-xl shadow-xl border max-w-md w-full ${
              toast.type === "error"
                ? "bg-danger/10 border-danger/30 text-danger"
                : toast.type === "offline"
                ? "bg-warning/10 border-warning/30 text-warning"
                : "bg-success/10 border-success/30 text-success"
            }`}
          >
            {toast.type === "offline" ? (
              <WifiOff className="w-5 h-5 shrink-0" />
            ) : toast.type === "error" ? (
              <AlertCircle className="w-5 h-5 shrink-0" />
            ) : (
              <RefreshCw className="w-5 h-5 shrink-0" />
            )}
            <span className="flex-1 text-sm font-medium">{toast.message}</span>
            {toast.action && (
              <button
                onClick={toast.action}
                className="text-sm font-semibold hover:opacity-80 transition-opacity"
              >
                {toast.actionLabel}
              </button>
            )}
            <button
              onClick={() => {
                toasts = toasts.filter((t) => t.id !== toast.id);
                notifyListeners();
              }}
              className="opacity-60 hover:opacity-100 transition-opacity"
            >
              <X className="w-4 h-4" />
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}
