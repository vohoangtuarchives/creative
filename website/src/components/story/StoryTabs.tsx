import { useState } from "react";
import { motion } from "framer-motion";
import { BookOpen, MessageSquare, Users, Sparkles } from "lucide-react";

const TABS = [
  { id: "chapters", label: "Chương", icon: BookOpen },
  { id: "reviews", label: "Đánh giá", icon: MessageSquare },
  { id: "community", label: "Cộng đồng", icon: Users },
  { id: "related", label: "Liên quan", icon: Sparkles },
] as const;

interface Props {
  defaultTab?: string;
  onTabChange?: (tab: string) => void;
}

export default function StoryTabs({ defaultTab = "chapters", onTabChange }: Props) {
  const [active, setActive] = useState(defaultTab);

  return (
    <div className="border-b border-border">
      <div className="flex gap-1 overflow-x-auto scrollbar-hide">
        {TABS.map((tab) => {
          const isActive = active === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => {
                setActive(tab.id);
                onTabChange?.(tab.id);
              }}
              className={`relative flex items-center gap-1.5 px-4 py-3 text-sm font-medium whitespace-nowrap transition-colors ${
                isActive ? "text-accent" : "text-text-muted hover:text-text"
              }`}
            >
              <tab.icon className="w-4 h-4" />
              {tab.label}
              {isActive && (
                <motion.div
                  className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent"
                  layoutId="story-tab-indicator"
                  transition={{ type: "spring", damping: 25, stiffness: 300 }}
                />
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}
