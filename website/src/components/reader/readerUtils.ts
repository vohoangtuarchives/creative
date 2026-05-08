export interface ReaderSettingsData {
  fontFamily: string;
  fontSize: number;
  lineHeight: number;
  theme: string;
  autoScroll: string;
  focusMode?: boolean;
}

const STORAGE_KEY = "creative-house-reader-settings";

export const DEFAULT_SETTINGS: ReaderSettingsData = {
  fontFamily: "Lora",
  fontSize: 17,
  lineHeight: 1.6,
  theme: "dark",
  autoScroll: "off",
  focusMode: false,
};

export function loadSettings(): ReaderSettingsData {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return { ...DEFAULT_SETTINGS, ...JSON.parse(raw) };
  } catch {}
  return DEFAULT_SETTINGS;
}

export function saveSettings(s: ReaderSettingsData) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(s));
}

export function applyTheme(theme: ReaderSettingsData["theme"]) {
  const html = document.documentElement;
  html.classList.remove("dark", "sepia", "night");
  if (theme === "light") {
    html.classList.remove("dark");
  } else if (theme === "dark") {
    html.classList.add("dark");
  } else if (theme === "sepia") {
    html.classList.add("dark", "sepia");
  } else if (theme === "night") {
    html.classList.add("dark", "night");
  }
}

export function applyReaderStyles(
  container: HTMLElement | null,
  settings: ReaderSettingsData
) {
  if (!container) return;
  const fontMap: Record<string, string> = {
    Lora: "'Lora', Georgia, serif",
    Merriweather: "'Merriweather', Georgia, serif",
    "Be Vietnam Pro": "'Be Vietnam Pro', system-ui, sans-serif",
    System: "system-ui, -apple-system, sans-serif",
  };
  container.style.fontFamily = fontMap[settings.fontFamily] || fontMap.Lora;
  container.style.fontSize = settings.fontSize + "px";
  container.style.lineHeight = String(settings.lineHeight);
}
