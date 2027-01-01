"use client";

import { useState } from "react";
import { Search, History } from "lucide-react";
import { Paginated } from "@/components/paginated";

const logs = [
  { id: "LOG01", time: "29/12/2026 14:32", user: "Nguyễn Văn A", action: "Cập nhật", target: "Bộ lọc cơ hội", detail: "Thêm lĩnh vực 'An toàn thông tin'", ip: "192.168.1.45" },
  { id: "LOG02", time: "29/12/2026 10:15", user: "Trần Thị B", action: "Tạo mới", target: "Gói thầu", detail: "Tạo gói thầu 'Hạ tầng mạng BV tỉnh Q'", ip: "192.168.1.22" },
  { id: "LOG03", time: "28/12/2026 16:48", user: "Lê Văn C", action: "Phê duyệt", target: "Quyết định Bid", detail: "Phê duyệt tham gia gói thầu KQ1", ip: "10.0.0.15" },
  { id: "LOG04", time: "28/12/2026 09:30", user: "Phạm Thị D", action: "Xóa", target: "Nguồn dữ liệu", detail: "Xóa nguồn 'Test Source'", ip: "192.168.1.33" },
  { id: "LOG05", time: "27/12/2026 15:20", user: "Nguyễn Văn A", action: "Cập nhật", target: "Đơn giá", detail: "Cập nhật giá Giám đốc dự án: 800K -> 850K", ip: "192.168.1.45" },
  { id: "LOG06", time: "27/12/2026 11:05", user: "Hoàng Văn E", action: "Tạo mới", target: "Nhân sự", detail: "Thêm nhân sự 'Đỗ Thị F'", ip: "192.168.1.56" },
  { id: "LOG07", time: "26/12/2026 17:42", user: "Trần Thị B", action: "Cập nhật", target: "Quy trình", detail: "Thay đổi SLA phê duyệt báo giá: 24h -> 12h", ip: "192.168.1.22" },
  { id: "LOG08", time: "26/12/2026 08:10", user: "Admin", action: "Cập nhật", target: "Vai trò", detail: "Thêm quyền 'Xuất báo cáo' cho vai trò Kế toán", ip: "10.0.0.1" },
];

function actionTag(action: string) {
  const map: Record<string, string> = {
    "Tạo mới": "bg-[var(--bf-g2)] text-[var(--bf-gd)]",
    "Cập nhật": "bg-[var(--bf-ambg)] text-[var(--bf-amt)]",
    "Xóa": "bg-[var(--bf-redbg)] text-[var(--bf-redt)]",
    "Phê duyệt": "bg-[var(--bf-vibg)] text-[var(--bf-vit)]",
  };
  return (
    <span className={`inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap ${map[action] || "bg-[var(--bf-n1)] text-[var(--bf-n1t)]"}`}>
      {action}
    </span>
  );
}

export default function AuditPage() {
  const [search, setSearch] = useState("");
  const filtered = logs.filter(
    (l) =>
      !search ||
      l.user.toLowerCase().includes(search.toLowerCase()) ||
      l.detail.toLowerCase().includes(search.toLowerCase()) ||
      l.target.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="flex flex-col gap-[14px]">
      <div>
        <h1>Nhật ký thay đổi</h1>
        <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
          Theo dõi mọi thao tác thay đổi trong hệ thống.
        </p>
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <header className="flex items-center gap-2 mb-[14px] flex-wrap">
          <div className="flex items-center gap-2">
            <History className="size-5 text-[var(--bf-g)]" />
            <h2 className="text-[17px] font-bold tracking-[-0.015em]">Lịch sử hoạt động</h2>
          </div>
          <div className="flex-1" />
          <div className="max-w-[320px] flex items-center gap-2 bg-[var(--bf-soft)] rounded-full px-[14px] h-[42px] flex-1">
            <Search className="size-[18px] text-[var(--bf-ink3)] flex-shrink-0" />
            <input
              className="border-0 bg-transparent outline-none w-full font-medium text-[13px]"
              placeholder="Tìm kiếm..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
        </header>

        <Paginated items={filtered} resetKey={search}>
          {(rows) => (
            <div className="overflow-x-auto -mx-2">
              <table className="w-full border-collapse">
                <thead>
                  <tr>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Thời gian</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Người dùng</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Thao tác</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Đối tượng</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Chi tiết</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">IP</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((l) => (
                    <tr key={l.id} className="group">
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] whitespace-nowrap rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {l.time}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {l.user}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {actionTag(l.action)}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium group-hover:bg-[var(--bf-soft)] transition-colors">
                        {l.target}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {l.detail}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-mono text-[12px] font-medium text-[var(--bf-ink3)] rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {l.ip}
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
