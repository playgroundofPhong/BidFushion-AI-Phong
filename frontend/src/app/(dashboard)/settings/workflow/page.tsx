"use client";

import { GitBranch } from "lucide-react";
import { Paginated } from "@/components/paginated";

const workflows = [
  { id: "WF01", name: "Phê duyệt tham gia", trigger: "Quyết định Bid/No-bid", steps: 3, approvers: "Trưởng phòng KD → GĐ Kỹ thuật → TGĐ", sla: "24 giờ", status: "active" },
  { id: "WF02", name: "Duyệt hồ sơ dự thầu", trigger: "Nộp HSDT nội bộ", steps: 2, approvers: "Trưởng phòng KD → TGĐ", sla: "48 giờ", status: "active" },
  { id: "WF03", name: "Duyệt báo giá", trigger: "Lập bảng giá dự thầu", steps: 2, approvers: "Kế toán trưởng → TGĐ", sla: "12 giờ", status: "active" },
  { id: "WF04", name: "Duyệt nhân sự dự án", trigger: "Phân bổ nhân sự", steps: 1, approvers: "Trưởng phòng Nhân sự", sla: "8 giờ", status: "inactive" },
];

export default function WorkflowPage() {
  return (
    <div className="flex flex-col gap-[14px]">
      <div className="flex items-end gap-[14px] flex-wrap">
        <div className="flex-1 min-w-[280px]">
          <h1>Quy trình phê duyệt</h1>
          <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
            Quản lý các quy trình phê duyệt trong hệ thống đấu thầu.
          </p>
        </div>
        <button className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all duration-200 active:scale-[0.96]">
          <GitBranch className="size-[16px]" />
          Thêm quy trình
        </button>
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <Paginated items={workflows}>
          {(rows) => (
            <div className="overflow-x-auto -mx-2">
              <table className="w-full border-collapse">
                <thead>
                  <tr>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Mã</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Tên quy trình</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Điều kiện kích hoạt</th>
                    <th className="text-center text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Số bước</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Chuỗi phê duyệt</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">SLA</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((w) => (
                    <tr key={w.id} className="group">
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-mono text-[12px] font-medium rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {w.id}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {w.name}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {w.trigger}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-center font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {w.steps}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {w.approvers}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium group-hover:bg-[var(--bf-soft)] transition-colors">
                        {w.sla}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <span className={`inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap ${
                          w.status === "active" ? "bg-[var(--bf-g2)] text-[var(--bf-gd)]" : "bg-[var(--bf-redbg)] text-[var(--bf-redt)]"
                        }`}>
                          {w.status === "active" ? "Đang dùng" : "Tạm tắt"}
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
