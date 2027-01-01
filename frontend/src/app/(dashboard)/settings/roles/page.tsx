"use client";

import { Shield } from "lucide-react";
import { Paginated } from "@/components/paginated";

const roles = [
  { id: "R01", name: "Tổng Giám đốc", code: "admin", users: 1, permissions: ["Toàn quyền hệ thống"], desc: "Quản trị viên cao nhất" },
  { id: "R02", name: "Trưởng phòng Kinh doanh", code: "sales_mgr", users: 2, permissions: ["Quản lý gói thầu", "Phê duyệt Bid/No-bid", "Xem báo cáo"], desc: "Quản lý phòng kinh doanh" },
  { id: "R03", name: "Nhân viên Kinh doanh", code: "sales", users: 5, permissions: ["Tạo gói thầu", "Phân tích HSMT", "Lập HSDT"], desc: "Thực hiện công việc đấu thầu" },
  { id: "R04", name: "Giám đốc Kỹ thuật", code: "tech_mgr", users: 1, permissions: ["Phê duyệt giải pháp", "Phân bổ nhân sự", "Xem báo cáo"], desc: "Duyệt giải pháp kỹ thuật" },
  { id: "R05", name: "Kế toán trưởng", code: "accountant", users: 1, permissions: ["Phê duyệt báo giá", "Xem chi phí", "Xuất báo cáo tài chính"], desc: "Duyệt tài chính và giá" },
  { id: "R06", name: "Xem báo cáo", code: "viewer", users: 3, permissions: ["Xem gói thầu", "Xem báo cáo"], desc: "Chỉ xem, không chỉnh sửa" },
];

export default function RolesPage() {
  return (
    <div className="flex flex-col gap-[14px]">
      <div className="flex items-end gap-[14px] flex-wrap">
        <div className="flex-1 min-w-[280px]">
          <h1>Vai trò và quyền</h1>
          <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
            Quản lý phân quyền truy cập hệ thống.
          </p>
        </div>
        <button className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all duration-200 active:scale-[0.96]">
          <Shield className="size-[16px]" />
          Thêm vai trò
        </button>
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <Paginated items={roles}>
          {(rows) => (
            <div className="overflow-x-auto -mx-2">
              <table className="w-full border-collapse">
                <thead>
                  <tr>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Vai trò</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Mã</th>
                    <th className="text-center text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Số người dùng</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Quyền hạn</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Mô tả</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.id} className="group">
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-bold text-[13px] rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <div className="flex items-center gap-2">
                          <Shield className="size-3.5 text-[var(--bf-g)]" />
                          {r.name}
                        </div>
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-mono text-[12px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {r.code}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-center font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {r.users}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <div className="flex flex-wrap gap-1">
                          {r.permissions.map((p) => (
                            <span key={p} className="inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap bg-[var(--bf-g2)] text-[var(--bf-gd)]">
                              {p}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {r.desc}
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
