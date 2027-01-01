"use client";

import { DollarSign } from "lucide-react";
import { Paginated } from "@/components/paginated";

const pricing = [
  { id: "DG01", category: "Nhân công", item: "Giám đốc dự án", unit: "Giờ", price: 850000, note: "Senior PM, PMP certified" },
  { id: "DG02", category: "Nhân công", item: "Kỹ sư hệ thống", unit: "Giờ", price: 650000, note: "5+ năm kinh nghiệm" },
  { id: "DG03", category: "Nhân công", item: "Kỹ sư phần mềm", unit: "Giờ", price: 550000, note: "Mid-level developer" },
  { id: "DG04", category: "Nhân công", item: "Kỹ thuật viên", unit: "Giờ", price: 350000, note: "Triển khai, cài đặt" },
  { id: "DG05", category: "Thiết bị", item: "Máy chủ rack 2U", unit: "Bộ", price: 85000000, note: "Dell/HP enterprise" },
  { id: "DG06", category: "Thiết bị", item: "Switch core L3", unit: "Bộ", price: 45000000, note: "48 port 10G" },
  { id: "DG07", category: "Phần mềm", item: "Bản quyền OS Server", unit: "License", price: 25000000, note: "Windows Server 2025" },
  { id: "DG08", category: "Dịch vụ", item: "Bảo hành mở rộng", unit: "Tháng", price: 5000000, note: "24/7 on-site support" },
];

function fmt(val: number): string {
  if (val >= 1e6) return `${(val / 1e6).toFixed(1)} tr`;
  return val.toLocaleString("vi-VN") + " đ";
}

export default function PricingPage() {
  return (
    <div className="flex flex-col gap-[14px]">
      <div className="flex items-end gap-[14px] flex-wrap">
        <div className="flex-1 min-w-[280px]">
          <h1>Đơn giá chi phí</h1>
          <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
            Bảng đơn giá tham khảo cho lập dự toán và báo giá.
          </p>
        </div>
        <button className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all duration-200 active:scale-[0.96]">
          <DollarSign className="size-[16px]" />
          Thêm đơn giá
        </button>
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <Paginated items={pricing}>
          {(rows) => (
            <div className="overflow-x-auto -mx-2">
              <table className="w-full border-collapse">
                <thead>
                  <tr>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Mã</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Danh mục</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Hạng mục</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Đơn vị</th>
                    <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Đơn giá</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Ghi chú</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((p) => (
                    <tr key={p.id} className="group">
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-mono text-[12px] font-medium rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {p.id}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <span className="inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap bg-[var(--bf-vibg)] text-[var(--bf-vit)]">
                          {p.category}
                        </span>
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {p.item}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {p.unit}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-right font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {fmt(p.price)}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {p.note}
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
