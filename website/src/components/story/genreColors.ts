export const GENRE_COLORS: Record<string, { bg: string; text: string }> = {
  "Tiên hiệp": { bg: "#4CAF5020", text: "#4CAF50" },
  "Đô thị": { bg: "#2196F320", text: "#2196F3" },
  "Ngôn tình": { bg: "#E91E6320", text: "#E91E63" },
  "Huyền huyễn": { bg: "#9C27B020", text: "#9C27B0" },
  "Khoa học viễn tưởng": { bg: "#00BCD420", text: "#00BCD4" },
  "Kinh dị": { bg: "#F4433620", text: "#F44336" },
  "Lịch sử": { bg: "#FF980020", text: "#FF9800" },
  "Hài hước": { bg: "#FFEB3B20", text: "#FFD600" },
  "Hành động": { bg: "#FF572220", text: "#FF5722" },
  "Tâm lý": { bg: "#79554820", text: "#795548" },
  "Trinh thám": { bg: "#607D8B20", text: "#607D8B" },
  "Phiêu lưu": { bg: "#8BC34A20", text: "#8BC34A" },
  "Fantasy": { bg: "#673AB720", text: "#673AB7" },
  "AI": { bg: "#FF6F0020", text: "#FF6F00" },
  "Viễn tưởng": { bg: "#00BCD420", text: "#00BCD4" },
  "Viết lách": { bg: "#3F51B520", text: "#3F51B5" },
  "Sáng tạo": { bg: "#E91E6320", text: "#E91E63" },
  "Tương lai": { bg: "#00BCD420", text: "#00BCD4" },
  "Công nghệ": { bg: "#2196F320", text: "#2196F3" },
  "Kỹ năng": { bg: "#4CAF5020", text: "#4CAF50" },
  "Học tập": { bg: "#FF980020", text: "#FF9800" },
  "Tự động hóa": { bg: "#607D8B20", text: "#607D8B" },
  "Lập trình": { bg: "#2196F320", text: "#2196F3" },
  "Kiến trúc": { bg: "#79554820", text: "#795548" },
  "Bền vững": { bg: "#4CAF5020", text: "#4CAF50" },
  "Môi trường": { bg: "#8BC34A20", text: "#8BC34A" },
  "Khởi nghiệp": { bg: "#FF572220", text: "#FF5722" },
  "Kinh doanh": { bg: "#FF980020", text: "#FF9800" },
  "Tài chính": { bg: "#4CAF5020", text: "#4CAF50" },
  "Tối giản": { bg: "#9E9E9E20", text: "#9E9E9E" },
  "Lối sống": { bg: "#FFEB3B20", text: "#FFD600" },
  "Hạnh phúc": { bg: "#E91E6320", text: "#E91E63" },
  "Tâm lý học": { bg: "#9C27B020", text: "#9C27B0" },
  "Du lịch": { bg: "#00BCD420", text: "#00BCD4" },
  "Văn hóa": { bg: "#FF980020", text: "#FF9800" },
  "Nông nghiệp": { bg: "#8BC34A20", text: "#8BC34A" },
  "Blockchain": { bg: "#FF6F0020", text: "#FF6F00" },
};

export function getGenreColor(genre: string) {
  return GENRE_COLORS[genre] || { bg: "#FF6F0020", text: "#FF6F00" };
}

export function getStatusBadge(status: string) {
  switch (status?.toLowerCase()) {
    case "ongoing":
    case "đang ra":
      return { label: "Đang ra", color: "bg-success/15 text-success" };
    case "completed":
    case "hoàn thành":
      return { label: "Hoàn thành", color: "bg-primary/15 text-primary-light" };
    case "hiatus":
    case "tạm dừng":
      return { label: "Tạm dừng", color: "bg-warning/15 text-warning" };
    default:
      return { label: status || "Không xác định", color: "bg-surface-2 text-text-muted" };
  }
}
