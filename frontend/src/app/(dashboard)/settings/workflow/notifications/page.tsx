"use client";

import { Bell } from "lucide-react";
import { Paginated } from "@/components/paginated";

const notifications = [
  { id: "TB01", event: "Gói thầu mới phù hợp", channel: "Email + Hệ thống", timing: "Ngay lập tức", recipients: "Phòng Kinh doanh", active: true },
  { id: "TB02", event: "Hạn nộp HSDT còn 7 ngày", channel: "Email + Hệ thống", timing: "7 ngày trước hạn", recipients: "Người phụ trách", active: true },
  { id: "TB03", event: "Hạn nộp HSDT còn 3 ngày", channel: "Email + SMS", timing: "3 ngày trước hạn", recipients: "Người phụ trách + Trưởng phòng", active: true },
  { id: "TB04", event: "Hạn nộp HSDT còn 1 ngày", channel: "Email + SMS + Hệ thống", timing: "1 ngày trước hạn", recipients: "Tất cả liên quan", active: true },
  { id: "TB05", event: "Phê duyệt chờ xử lý", channel: "Email + Hệ thống", timing: "Ngay lập tức", recipients: "Người phê duyệt", active: true },
  { id: "TB06", event: "Phê duyệt quá hạn SLA", channel: "Email + SMS", timing: "Khi quá SLA", recipients: "Cấp trên trực tiếp", active: true },
  { id: "TB07", event: "Kết quả đấu thầu", channel: "Email", timing: "Khi có kết quả", recipients: "Phòng Kinh doanh + TGĐ", active: false },
  { id: "TB08", event: "Nguồn dữ liệu mất kết nối", channel: "Email + Hệ thống", timing: "Sau 2 lần thất bại", recipients: "Quản trị viên", active: true },
];

export default function NotificationsPage() {
  return (
    <div className="flex flex-col gap-[14px]">
      <div className="flex items-end gap-[14px] flex-wrap">
        <div className="flex-1 min-w-[280px]">
          <h1>Thông báo và nhắc hạn</h1>
          <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
            Cấu hình thông báo tự động và nhắc nhở theo hạn chót.
          </p>
        </div>
        <button className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all duration-200 active:scale-[0.96]">
          <Bell className="size-[16px]" />
          Thêm thông báo
        </button>
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <Paginated items={notifications}>
          {(rows) => (
            <div className="overflow-x-auto -mx-2">
              <table className="w-full border-collapse">
                <thead>
                  <tr>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Sự kiện</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Kênh</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Thời điểm</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Người nhận</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((n) => (
                    <tr key={n.id} className="group">
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] font-bold text-[13px] rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {n.event}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {n.channel}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium group-hover:bg-[var(--bf-soft)] transition-colors">
                        {n.timing}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {n.recipients}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <span className={`inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap ${
                          n.active ? "bg-[var(--bf-g2)] text-[var(--bf-gd)]" : "bg-[var(--bf-redbg)] text-[var(--bf-redt)]"
                        }`}>
                          {n.active ? "Bật" : "Tắt"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Paginated>
      </div>
    </div>
  );
}
