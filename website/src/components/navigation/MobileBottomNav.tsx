import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { Home, Search, BookOpen, Users, User } from "lucide-react";
import { getBookmarks, getNotifications } from "../../lib/apiClient";

const NAV_ITEMS = [
  { href: "/", label: "Trang chủ", icon: Home },
  { href: "/tim-kiem", label: "Tìm kiếm", icon: Search },
  { href: "/thu-vien", label: "Thư viện", icon: BookOpen },
  { href: "/cong-dong", label: "Cộng đồng", icon: Users },
  { href: "/tai-khoan", label: "Tôi", icon: User },
] as const;

export default function MobileBottomNav() {
  const [activePath, setActivePath] = useState("/");
  const [libraryCount, setLibraryCount] = useState(0);
  const [notifCount, setNotifCount] = useState(0);

  useEffect(() => {
    setActivePath(window.location.pathname);

    try {
      const lib = JSON.parse(localStorage.getItem("ch-library") || "[]");
      setLibraryCount(lib.length);
    } catch {}

    getBookmarks()
      .then((data) => {
        const apiCount = (data.bookmarks || []).length;
        const localSlugs = new Set(JSON.parse(localStorage.getItem("ch-library") || "[]"));
        (data.bookmarks || []).forEach((b: any) => localSlugs.add(b.novel_slug));
        setLibraryCount(localSlugs.size);
      })
      .catch(() => {});

    getNotifications(50)
      .then((data) => {
        const unread = (data.notifications || []).filter((n: any) => !n.is_read).length;
        setNotifCount(unread);
      })
      .catch(() => {});
  }, []);

  return (
    <nav className="md:hidden fixed bottom-0 left-0 right-0 z-50 bg-bg/95 backdrop-blur-md border-t border-border">
      <div className="flex items-center justify-around h-14 pb-safe">
        {NAV_ITEMS.map((item) => {
          const isActive =
            activePath === item.href ||
            (item.href !== "/" && activePath.startsWith(item.href));
          return (
            <a
              key={item.href}
              href={item.href}
              className={`flex flex-col items-center justify-center gap-0.5 w-16 h-full relative transition-colors ${
                isActive ? "text-accent" : "text-text-muted"
              }`}
            >
              <div className="relative">
                <item.icon className="w-5 h-5" />
                {item.href === "/thu-vien" && libraryCount > 0 && (
                  <span className="absolute -top-1.5 -right-2 min-w-[16px] h-4 px-1 rounded-full bg-accent text-white text-[10px] font-bold flex items-center justify-center">
                    {libraryCount}
                  </span>
                )}
                {item.href === "/tai-khoan" && notifCount > 0 && (
                  <span className="absolute -top-1.5 -right-2 min-w-[16px] h-4 px-1 rounded-full bg-danger text-white text-[10px] font-bold flex items-center justify-center">
                    {notifCount}
                  </span>
                )}
              </div>
              <span className="text-[10px] font-medium">{item.label}</span>
              {isActive && (
                <motion.div
                  className="absolute -top-px left-1/2 -translate-x-1/2 w-8 h-0.5 bg-accent rounded-full"
                  layoutId="bottom-nav-indicator"
                  transition={{ type: "spring", damping: 25, stiffness: 300 }}
                />
              )}
            </a>
          );
        })}
      </div>
    </nav>
  );
}
