"use client";

import { FileText } from "lucide-react";
import { Paginated } from "@/components/paginated";

const documents = [
  { id: "TL01", name: "Đơn dự thầu", format: "PDF", required: true, template: true, desc: "Đơn dự thầu theo mẫu HSMT" },
  { id: "TL02", name: "Thỏa thuận liên danh", format: "PDF", required: false, template: true, desc: "Nếu dự thầu liên danh" },
  { id: "TL03", name: "Bảo lãnh dự thầu", format: "PDF", required: true, template: false, desc: "Bảo lãnh ngân hàng hoặc bảo hiểm" },
  { id: "TL04", name: "Hồ sơ năng lực", format: "PDF/DOCX", required: true, template: true, desc: "Năng lực kinh nghiệm, tài chính, nhân sự" },
  { id: "TL05", name: "Bảng giá dự thầu", format: "XLSX", required: true, template: true, desc: "Bảng tổng hợp giá dự thầu chi tiết" },
  { id: "TL06", name: "Giải pháp kỹ thuật", format: "PDF/DOCX", required: true, template: true, desc: "Đề xuất giải pháp kỹ thuật" },
  { id: "TL07", name: "Tiến độ thực hiện", format: "PDF/XLSX", required: true, template: true, desc: "Kế hoạch và mốc triển khai" },
  { id: "TL08", name: "Chứng chỉ ISO", format: "PDF", required: false, template: false, desc: "Bản sao chứng chỉ ISO còn hiệu lực" },
];

export default function DocumentsPage() {
  return (
    <div className="flex flex-col gap-[14px]">
      <div className="flex items-end gap-[14px] flex-wrap">
        <div className="flex-1 min-w-[280px]">
          <h1>Tài liệu luôn phải nộp</h1>
          <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
            Danh sách tài liệu bắt buộc và tùy chọn trong hồ sơ dự thầu.
          </p>
        </div>
        <button className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all duration-200 active:scale-[0.96]">
          <FileText className="size-[16px]" />
          Thêm tài liệu
        </button>
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <Paginated items={documents}>
          {(rows) => (
            <div className="overflow-x-auto -mx-2">
              <table className="w-full border-collapse">
                <thead>
                  <tr>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Mã</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Tên tài liệu</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Định dạng</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Bắt buộc</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Có mẫu</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Mô tả</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((d) => (
                    <tr key={d.id} className="group">
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-mono text-[12px] font-medium rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {d.id}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {d.name}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {d.format}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <span className={`inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap ${
                          d.required ? "bg-[var(--bf-redbg)] text-[var(--bf-redt)]" : "bg-[var(--bf-ambg)] text-[var(--bf-amt)]"
                        }`}>
                          {d.required ? "Bắt buộc" : "Tùy chọn"}
                        </span>
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <span className={`inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap ${
                          d.template ? "bg-[var(--bf-g2)] text-[var(--bf-gd)]" : "bg-[var(--bf-n1)] text-[var(--bf-n1t)]"
                        }`}>
                          {d.template ? "Có" : "Không"}
                        </span>
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {d.desc}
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
