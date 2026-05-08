import { useState } from "react";
import { motion } from "framer-motion";
import {
  BookOpen,
  Clock,
  Trophy,
  Settings,
  User,
} from "lucide-react";
import LibraryView from "./LibraryView";
import ReadingStreak from "./ReadingStreak";
import HistoryTimeline from "./HistoryTimeline";
import { getBookmarks, getReaderHistory, getNotifications } from "../../lib/apiClient";

interface Novel {
  slug: string;
  title: string;
  genre: string[];
  chapters_written: number;
  total_chapters_planned: number;
}

const TABS = [
  { id: "library", label: "Thư viện", icon: BookOpen },
  { id: "history", label: "Lịch sử", icon: Clock },
  { id: "achievements", label: "Thành tựu", icon: Trophy },
  { id: "settings", label: "Cài đặt", icon: Settings },
] as const;

interface Props {
  novels: Novel[];
}

export default function ProfileShell({ novels }: Props) {
  const [activeTab, setActiveTab] = useState("library");

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      {/* Profile Header */}
      <div className="flex items-center gap-4 mb-8">
        <div className="w-16 h-16 rounded-full bg-gradient-to-br from-accent/20 to-accent/5 border-2 border-accent/30 flex items-center justify-center text-2xl">
          👤
        </div>
        <div>
          <h1 className="text-xl font-bold text-text">Độc giả</h1>
          <p className="text-sm text-text-secondary">Thành viên Creative House</p>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 mb-6 bg-surface-2 rounded-xl p-1 overflow-x-auto">
        {TABS.map((tab) => {
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex-1 flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-lg text-sm font-medium whitespace-nowrap transition-all ${
                isActive
                  ? "bg-surface text-accent shadow-sm"
                  : "text-text-muted hover:text-text"
              }`}
            >
              <tab.icon className="w-4 h-4" />
              <span className="hidden sm:inline">{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* Tab Content */}
      <motion.div
        key={activeTab}
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2 }}
      >
        {activeTab === "library" && <LibraryView novels={novels} />}
        {activeTab === "history" && <HistoryTimeline novels={novels} />}
        {activeTab === "achievements" && <ReadingStreak />}
        {activeTab === "settings" && <ProfileSettings />}
      </motion.div>
    </div>
  );
}

function ProfileSettings() {
  const [notifications, setNotifications] = useState(true);
  const [autoScroll, setAutoScroll] = useState(false);

  const clearAllData = () => {
    if (confirm("Bạn có chắc muốn xóa toàn bộ dữ liệu đọc truyện?")) {
      localStorage.removeItem("ch-library");
      localStorage.removeItem("ch-streak-data");
      localStorage.removeItem("ch-history");
      // Keep reader settings
      window.location.reload();
    }
  };

  const exportData = async () => {
    const readerId = localStorage.getItem("ch-reader-id") || "";
    const data: Record<string, any> = {
      exported_at: new Date().toISOString(),
      localStorage: {},
      api_data: {},
    };
    
    // Local data
    for (const key of Object.keys(localStorage)) {
      if (key.startsWith("ch-")) {
        try {
          data.localStorage[key] = JSON.parse(localStorage.getItem(key) || "null");
        } catch {
          data.localStorage[key] = localStorage.getItem(key);
        }
      }
    }
    
    // API data
    try {
      const [bookmarks, history, notifications] = await Promise.all([
        getBookmarks().catch(() => null),
        getReaderHistory(200).catch(() => null),
        getNotifications(50).catch(() => null),
      ]);
      data.api_data = { bookmarks, history, notifications };
    } catch {}
    
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `creative-house-export-${new Date().toISOString().split("T")[0]}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="p-4 bg-surface border border-border rounded-xl space-y-4">
        <h3 className="text-sm font-semibold text-text">🔔 Thông báo</h3>
        <div className="flex items-center justify-between">
          <span className="text-sm text-text-secondary">Thông báo chương mới</span>
          <button
            onClick={() => setNotifications((p) => !p)}
            className={`relative w-11 h-6 rounded-full transition-colors ${
              notifications ? "bg-accent" : "bg-surface-2 border border-border"
            }`}
          >
            <div
              className={`absolute top-0.5 w-5 h-5 rounded-full bg-white shadow-sm transition-transform ${
                notifications ? "translate-x-5.5" : "translate-x-0.5"
              }`}
            />
          </button>
        </div>
      </div>

      <div className="p-4 bg-surface border border-border rounded-xl space-y-4">
        <h3 className="text-sm font-semibold text-text">📖 Đọc truyện</h3>
        <div className="flex items-center justify-between">
          <span className="text-sm text-text-secondary">Tự động cuộn mặc định</span>
          <button
            onClick={() => setAutoScroll((p) => !p)}
            className={`relative w-11 h-6 rounded-full transition-colors ${
              autoScroll ? "bg-accent" : "bg-surface-2 border border-border"
            }`}
          >
            <div
              className={`absolute top-0.5 w-5 h-5 rounded-full bg-white shadow-sm transition-transform ${
                autoScroll ? "translate-x-5.5" : "translate-x-0.5"
              }`}
            />
          </button>
        </div>
      </div>

      <div className="p-4 bg-surface border border-border rounded-xl space-y-4">
        <h3 className="text-sm font-semibold text-text">📥 Xuất dữ liệu</h3>
        <p className="text-xs text-text-secondary">
          Tải về toàn bộ dữ liệu đọc truyện của bạn (thư viện, lịch sử, bookmarks) dưới dạng JSON.
        </p>
        <button
          onClick={exportData}
          className="px-4 py-2 bg-primary/10 text-primary-light rounded-lg text-sm font-medium hover:bg-primary/20 transition-colors"
        >
          Xuất dữ liệu
        </button>
      </div>

      <div className="p-4 bg-surface border border-danger/30 rounded-xl">
        <h3 className="text-sm font-semibold text-danger mb-2">⚠️ Vùng nguy hiểm</h3>
        <p className="text-xs text-text-secondary mb-3">
          Xóa toàn bộ dữ liệu thư viện, lịch sử và streak. Cài đặt đọc truyện sẽ được giữ lại.
        </p>
        <button
          onClick={clearAllData}
          className="px-4 py-2 bg-danger/10 text-danger rounded-lg text-sm font-medium hover:bg-danger/20 transition-colors"
        >
          Xóa toàn bộ dữ liệu
        </button>
      </div>
    </div>
  );
}
