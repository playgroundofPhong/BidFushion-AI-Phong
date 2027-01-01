"use client";

import { Database, RefreshCw } from "lucide-react";
import { Paginated } from "@/components/paginated";

const sources = [
  { name: "Hop thu TBMT", type: "Nguon goi thau", cost: "Mien phi", schedule: "Theo lich quet chung", status: "ok", lastSync: "Hom nay 06:00" },
  { name: "DauThau.info", type: "Nguon goi thau", cost: "Tra phi", schedule: "Theo lich quet chung", status: "ok", lastSync: "Hom nay 06:00" },
  { name: "SAP ERP", type: "ERP", cost: "Mien phi", schedule: "Moi ngay", status: "ok", lastSync: "Hom nay 06:00" },
  { name: "MISA", type: "Ke toan", cost: "Mien phi", schedule: "Moi tuan", status: "ok", lastSync: "23/12/2026" },
  { name: "FastWork", type: "Nhan su", cost: "Mien phi", schedule: "Moi ngay", status: "error", lastSync: "21/12/2026" },
].map((s) => ({
  name: s.name === "Hop thu TBMT" ? "Hộp thư TBMT" : s.name,
  type: s.type === "Nguon goi thau" ? "Nguồn gói thầu" : s.type === "Ke toan" ? "Kế toán" : s.type === "Nhan su" ? "Nhân sự" : s.type,
  cost: s.cost === "Mien phi" ? "Miễn phí" : s.cost === "Tra phi" ? "Trả phí" : s.cost,
  schedule: s.schedule === "Theo lich quet chung" ? "Theo lịch quét chung" : s.schedule === "Moi ngay" ? "Mỗi ngày" : s.schedule === "Moi tuan" ? "Mỗi tuần" : s.schedule,
  status: s.status,
  lastSync: s.lastSync === "Hom nay 06:00" ? "Hôm nay 06:00" : s.lastSync,
}));

export default function SourcesPage() {
  return (
    <div className="flex flex-col gap-[14px]">
      <div className="flex items-end gap-[14px] flex-wrap">
        <div className="flex-1 min-w-[280px]">
          <h1>Nguồn dữ liệu</h1>
          <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
            Quản lý các nguồn dữ liệu kết nối với hệ thống.
          </p>
        </div>
        <button className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all duration-200 active:scale-[0.96]">
          <Database className="size-[16px]" />
          Thêm nguồn
        </button>
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <Paginated items={sources}>
          {(rows) => (
            <div className="overflow-x-auto -mx-2">
              <table className="w-full border-collapse">
                <thead>
                  <tr>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Tên nguồn</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Loại</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Chi phí</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Lịch quét</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Trạng thái</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Đồng bộ lần cuối</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((s) => (
                    <tr key={s.name} className="group">
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-bold text-[13px] rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <div className="flex items-center gap-2">
                          <RefreshCw className="size-4 text-[var(--bf-ink3)]" />
                          {s.name}
                        </div>
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {s.type}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <span className={`inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap ${
                          s.cost === "Miễn phí" ? "bg-[var(--bf-g2)] text-[var(--bf-gd)]" : "bg-[var(--bf-ambg)] text-[var(--bf-amt)]"
                        }`}>
                          {s.cost}
                        </span>
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium group-hover:bg-[var(--bf-soft)] transition-colors">
                        {s.schedule}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <span className={`inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap ${
                          s.status === "ok" ? "bg-[var(--bf-g2)] text-[var(--bf-gd)]" : "bg-[var(--bf-redbg)] text-[var(--bf-redt)]"
                        }`}>
                          {s.status === "ok" ? "Hoạt động tốt" : "Mất kết nối"}
                        </span>
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {s.lastSync}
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
