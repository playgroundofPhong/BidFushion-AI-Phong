"use client";

import { Users } from "lucide-react";
import { Paginated } from "@/components/paginated";

const resources = [
  { id: "NL01", name: "Nguyễn Văn A", position: "Giám đốc dự án", level: "Senior", totalHours: 1760, usedHours: 1420, projects: 3, status: "busy" },
  { id: "NL02", name: "Trần Thị B", position: "Kỹ sư hệ thống", level: "Senior", totalHours: 1760, usedHours: 880, projects: 2, status: "available" },
  { id: "NL03", name: "Lê Văn C", position: "Chuyên gia tư vấn", level: "Lead", totalHours: 1760, usedHours: 1600, projects: 4, status: "busy" },
  { id: "NL04", name: "Phạm Thị D", position: "Kỹ sư phần mềm", level: "Mid", totalHours: 1760, usedHours: 440, projects: 1, status: "available" },
  { id: "NL05", name: "Hoàng Văn E", position: "Kỹ sư mạng", level: "Senior", totalHours: 1760, usedHours: 1320, projects: 3, status: "busy" },
  { id: "NL06", name: "Đỗ Thị F", position: "Kế toán dự án", level: "Mid", totalHours: 1760, usedHours: 660, projects: 2, status: "available" },
];

export default function ResourcesPage() {
  const availableCount = resources.filter((r) => r.status === "available").length;

  return (
    <div className="flex flex-col gap-[14px]">
      <div className="flex items-end gap-[14px] flex-wrap">
        <div className="flex-1 min-w-[280px]">
          <h1>Nhân lực dự thầu</h1>
          <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
            Quản lý nguồn lực nhân sự và theo dõi giờ công.
          </p>
        </div>
        <button className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all duration-200 active:scale-[0.96]">
          <Users className="size-[16px]" />
          Thêm nhân sự
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-[14px]">
        {[
          { label: "Tổng nhân sự", value: resources.length },
          { label: "Sẵn sàng", value: availableCount },
          { label: "Đang tham gia dự án", value: resources.length - availableCount },
        ].map((kpi) => (
          <div key={kpi.label} className="bg-[var(--bf-card)] rounded-[22px] p-[18px] transition-all duration-250 hover:bg-[var(--bf-inv)] hover:text-white">
            <span className="font-semibold text-[13px] opacity-75">{kpi.label}</span>
            <strong className="block text-[30px] font-semibold tracking-[-0.04em] my-1 leading-[1.15]">{kpi.value}</strong>
          </div>
        ))}
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <Paginated items={resources}>
          {(rows) => (
            <div className="overflow-x-auto -mx-2">
              <table className="w-full border-collapse">
                <thead>
                  <tr>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Họ tên</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Vị trí</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Cấp độ</th>
                    <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Tổng giờ/năm</th>
                    <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Đã dùng</th>
                    <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Còn lại</th>
                    <th className="text-center text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Dự án</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.id} className="group">
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-bold text-[13px] rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {r.name}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {r.position}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <span className="inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap bg-[var(--bf-vibg)] text-[var(--bf-vit)]">
                          {r.level}
                        </span>
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-right text-[13px] font-medium group-hover:bg-[var(--bf-soft)] transition-colors">
                        {r.totalHours.toLocaleString()}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-right font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {r.usedHours.toLocaleString()}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-right font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <span className={(r.totalHours - r.usedHours) < 500 ? "text-[var(--bf-redt)]" : "text-[var(--bf-gd)]"}>
                          {(r.totalHours - r.usedHours).toLocaleString()}
                        </span>
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-center font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {r.projects}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <span className={`inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap ${
                          r.status === "available" ? "bg-[var(--bf-g2)] text-[var(--bf-gd)]" : "bg-[var(--bf-ambg)] text-[var(--bf-amt)]"
                        }`}>
                          {r.status === "available" ? "Sẵn sàng" : "Đang bận"}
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
