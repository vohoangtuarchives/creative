import { useState, useEffect, useMemo } from "react";
import { motion } from "framer-motion";
import { Flame, Target, Trophy, Calendar } from "lucide-react";
import { getReaderHistory } from "../../lib/apiClient";

interface Props {
  novelSlug?: string;
}

export default function ReadingStreak({}: Props) {
  const [streakData, setStreakData] = useState<Record<string, number>>({});
  const [currentStreak, setCurrentStreak] = useState(0);
  const [longestStreak, setLongestStreak] = useState(0);
  const [dailyGoal] = useState(3); // chapters per day
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getReaderHistory(200)
      .then((data) => {
        const history = data.history || [];
        if (history.length > 0) {
          const daily: Record<string, number> = {};
          history.forEach((h: any) => {
            const date = h.timestamp.split("T")[0];
            daily[date] = (daily[date] || 0) + 1;
          });
          setStreakData(daily);
          calculateStreaks(daily);
        } else {
          try {
            const raw = localStorage.getItem("ch-streak-data");
            if (raw) {
              const d = JSON.parse(raw);
              setStreakData(d);
              calculateStreaks(d);
            }
          } catch {}
        }
        setLoading(false);
      })
      .catch(() => {
        try {
          const raw = localStorage.getItem("ch-streak-data");
          if (raw) {
            const d = JSON.parse(raw);
            setStreakData(d);
            calculateStreaks(d);
          }
        } catch {}
        setLoading(false);
      });
  }, []);

  const calculateStreaks = (data: Record<string, number>) => {
    const dates = Object.keys(data).sort();
    if (dates.length === 0) return;

    let current = 0;
    let longest = 0;
    let temp = 0;

    const today = new Date().toISOString().split("T")[0];
    const yesterday = new Date(Date.now() - 86400000).toISOString().split("T")[0];

    // Calculate current streak
    if (data[today] || data[yesterday]) {
      let checkDate = data[today] ? today : yesterday;
      while (data[checkDate]) {
        current++;
        checkDate = new Date(new Date(checkDate).getTime() - 86400000)
          .toISOString()
          .split("T")[0];
      }
    }

    // Calculate longest streak
    for (let i = 0; i < dates.length; i++) {
      if (i === 0) {
        temp = 1;
      } else {
        const prev = new Date(dates[i - 1]);
        const curr = new Date(dates[i]);
        const diff = (curr.getTime() - prev.getTime()) / 86400000;
        if (diff === 1) {
          temp++;
        } else {
          temp = 1;
        }
      }
      longest = Math.max(longest, temp);
    }

    setCurrentStreak(current);
    setLongestStreak(longest);
  };

  // Generate last 84 days (12 weeks) for heatmap
  const heatmapDays = useMemo(() => {
    const days = [];
    const today = new Date();
    for (let i = 83; i >= 0; i--) {
      const d = new Date(today.getTime() - i * 86400000);
      const key = d.toISOString().split("T")[0];
      days.push({
        date: key,
        count: streakData[key] || 0,
        dayOfWeek: d.getDay(),
      });
    }
    return days;
  }, [streakData]);

  const getIntensity = (count: number) => {
    if (count === 0) return "bg-surface-2";
    if (count < 2) return "bg-accent/30";
    if (count < 4) return "bg-accent/50";
    if (count < 6) return "bg-accent/70";
    return "bg-accent";
  };

  if (loading) {
    return (
      <div className="space-y-8">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-24 bg-surface-2 rounded-xl animate-pulse" />
          ))}
        </div>
        <div className="h-48 bg-surface-2 rounded-xl animate-pulse" />
        <div className="h-40 bg-surface-2 rounded-xl animate-pulse" />
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Stats Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="p-4 bg-surface border border-border rounded-xl text-center">
          <div className="flex items-center justify-center gap-1 mb-1">
            <Flame className="w-5 h-5 text-accent" />
            <span className="text-2xl font-bold text-text">{currentStreak}</span>
          </div>
          <span className="text-xs text-text-secondary">Streak hiện tại</span>
        </div>
        <div className="p-4 bg-surface border border-border rounded-xl text-center">
          <div className="flex items-center justify-center gap-1 mb-1">
            <Trophy className="w-5 h-5 text-warning" />
            <span className="text-2xl font-bold text-text">{longestStreak}</span>
          </div>
          <span className="text-xs text-text-secondary">Streak dài nhất</span>
        </div>
        <div className="p-4 bg-surface border border-border rounded-xl text-center">
          <div className="flex items-center justify-center gap-1 mb-1">
            <Target className="w-5 h-5 text-success" />
            <span className="text-2xl font-bold text-text">{dailyGoal}</span>
          </div>
          <span className="text-xs text-text-secondary">Mục tiêu/ngày</span>
        </div>
        <div className="p-4 bg-surface border border-border rounded-xl text-center">
          <div className="flex items-center justify-center gap-1 mb-1">
            <Calendar className="w-5 h-5 text-primary-light" />
            <span className="text-2xl font-bold text-text">
              {Object.values(streakData).reduce((a, b) => a + b, 0)}
            </span>
          </div>
          <span className="text-xs text-text-secondary">Tổng chương</span>
        </div>
      </div>

      {/* Calendar Heatmap */}
      <div className="p-4 bg-surface border border-border rounded-xl">
        <h3 className="text-sm font-semibold text-text mb-4 flex items-center gap-2">
          <Calendar className="w-4 h-4 text-text-secondary" />
          Lịch đọc 12 tuần qua
        </h3>
        <div className="flex gap-1 overflow-x-auto pb-2">
          {Array.from({ length: 12 }, (_, week) => (
            <div key={week} className="flex flex-col gap-1">
              {Array.from({ length: 7 }, (_, day) => {
                const idx = week * 7 + day;
                const dayData = heatmapDays[idx];
                if (!dayData) return <div key={day} className="w-3 h-3" />;
                return (
                  <div
                    key={day}
                    className={`w-3 h-3 rounded-sm ${getIntensity(dayData.count)} transition-colors`}
                    title={`${dayData.date}: ${dayData.count} chương`}
                  />
                );
              })}
            </div>
          ))}
        </div>
        <div className="flex items-center gap-3 mt-3 text-xs text-text-secondary">
          <span>Ít</span>
          <div className="flex gap-1">
            <div className="w-3 h-3 rounded-sm bg-surface-2" />
            <div className="w-3 h-3 rounded-sm bg-accent/30" />
            <div className="w-3 h-3 rounded-sm bg-accent/50" />
            <div className="w-3 h-3 rounded-sm bg-accent/70" />
            <div className="w-3 h-3 rounded-sm bg-accent" />
          </div>
          <span>Nhiều</span>
        </div>
      </div>

      {/* Badges */}
      <div className="p-4 bg-surface border border-border rounded-xl">
        <h3 className="text-sm font-semibold text-text mb-4">🏅 Thành tựu</h3>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { icon: "📖", name: "Đọc thử", desc: "Đọc 1 chương", unlocked: currentStreak > 0 },
            { icon: "🔥", name: "Khởi đầu", desc: "3 ngày liên tiếp", unlocked: currentStreak >= 3 },
            { icon: "⚡", name: "Tốc độ", desc: "10 chương/ngày", unlocked: Object.values(streakData).some(c => c >= 10) },
            { icon: "👑", name: "Bền bỉ", desc: "7 ngày streak", unlocked: longestStreak >= 7 },
            { icon: "🌙", name: "Cú đêm", desc: "Đọc sau 22h", unlocked: false },
            { icon: "💎", name: "VIP", desc: "Đọc 100 chương", unlocked: Object.values(streakData).reduce((a, b) => a + b, 0) >= 100 },
            { icon: "🎯", name: "Hoàn thành", desc: "Đọc xong 1 truyện", unlocked: false },
            { icon: "🚀", name: "Siêu sao", desc: "30 ngày streak", unlocked: longestStreak >= 30 },
          ].map((badge) => (
            <div
              key={badge.name}
              className={`p-3 rounded-xl border text-center transition-all ${
                badge.unlocked
                  ? "bg-accent/10 border-accent/30"
                  : "bg-surface-2 border-border opacity-50"
              }`}
            >
              <div className="text-2xl mb-1">{badge.icon}</div>
              <div className={`text-sm font-medium ${badge.unlocked ? "text-accent" : "text-text-muted"}`}>
                {badge.name}
              </div>
              <div className="text-[10px] text-text-secondary mt-0.5">{badge.desc}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
