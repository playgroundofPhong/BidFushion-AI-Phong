/**
 * Giờ công, giá bid/giá trúng, nguồn lực và chiến lược đang ẩn trong giai đoạn MVP.
 * Đổi thành `true` để hiện lại.
 */
export const SHOW_BID_PLANNING: boolean = false;

/** Donut và bảng kết quả đấu thầu ở Tổng quan (đang dùng dữ liệu mẫu). */
export const SHOW_BID_RESULTS: boolean = false;

/** Các màn cấu hình và quản trị đang ẩn trong giai đoạn MVP. */
export const SHOW_STATIC_SETTINGS: boolean = false;

export const STATIC_SETTINGS_PAGES: readonly string[] = [
  "/settings/company/categories",
  "/settings/company/filter",
  "/settings/company/sources",
  "/settings/workflow",
  "/settings/workflow/criteria",
  "/settings/workflow/documents",
  "/settings/workflow/notifications",
  "/settings/roles",
  "/settings/audit",
  "/settings/company",
  "/admin/users",
  "/tenders/manage",
];
