"use client";

import { Target } from "lucide-react";
import { Paginated } from "@/components/paginated";

const criteria = [
  { id: "TC01", name: "Năng lực tài chính", weight: 15, type: "Điểm số", maxScore: 100, desc: "Doanh thu, vốn chủ sở hữu, tỷ lệ nợ" },
  { id: "TC02", name: "Kinh nghiệm tương tự", weight: 25, type: "Điểm số", maxScore: 100, desc: "Số HĐ tương tự, giá trị, thời gian" },
  { id: "TC03", name: "Nhân sự chủ chốt", weight: 20, type: "Điểm số", maxScore: 100, desc: "Chứng chỉ, kinh nghiệm, số lượng" },
  { id: "TC04", name: "Giải pháp kỹ thuật", weight: 25, type: "Điểm số", maxScore: 100, desc: "Phù hợp yêu cầu, sáng tạo, khả thi" },
  { id: "TC05", name: "Tiến độ thực hiện", weight: 10, type: "Đạt/Không", maxScore: 1, desc: "Kế hoạch triển khai, mốc giao hàng" },
  { id: "TC06", name: "Chứng chỉ ISO/CMMI", weight: 5, type: "Đạt/Không", maxScore: 1, desc: "Chứng chỉ còn hiệu lực" },
];

export default function CriteriaPage() {
  return (
    <div className="flex flex-col gap-[14px]">
      <div className="flex items-end gap-[14px] flex-wrap">
        <div className="flex-1 min-w-[280px]">
          <h1>Tiêu chí đánh giá</h1>
          <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
            Cấu hình bộ tiêu chí đánh giá năng lực nhà thầu.
          </p>
        </div>
        <button className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all duration-200 active:scale-[0.96]">
          <Target className="size-[16px]" />
          Thêm tiêu chí
        </button>
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <Paginated items={criteria}>
          {(rows) => (
            <div className="overflow-x-auto -mx-2">
              <table className="w-full border-collapse">
                <thead>
                  <tr>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Mã</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Tiêu chí</th>
                    <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Trọng số (%)</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Loại</th>
                    <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Điểm tối đa</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Mô tả</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((c) => (
                    <tr key={c.id} className="group">
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-mono text-[12px] font-medium rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {c.id}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {c.name}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-right font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {c.weight}%
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <span className={`inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap ${
                          c.type === "Điểm số" ? "bg-[var(--bf-vibg)] text-[var(--bf-vit)]" : "bg-[var(--bf-ambg)] text-[var(--bf-amt)]"
                        }`}>
                          {c.type}
                        </span>
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-right font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {c.maxScore}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {c.desc}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Paginated>

        <div className="mt-4 pt-4 border-t border-[var(--bf-line)] flex items-center justify-between">
          <span className="text-[13px] font-medium text-[var(--bf-ink2)]">Tổng trọng số</span>
          <span className="text-[15px] font-bold text-[var(--bf-gd)]">
            {criteria.reduce((sum, c) => sum + c.weight, 0)}%
          </span>
        </div>
      </div>
    </div>
  );
}
