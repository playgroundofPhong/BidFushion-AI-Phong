"use client";

import { useState } from "react";
import { Tag } from "lucide-react";
import { Paginated } from "@/components/paginated";

const categoryTypes = [
  { key: "field", label: "Lĩnh vực" },
  { key: "region", label: "Khu vực" },
  { key: "method", label: "Hình thức" },
  { key: "cert", label: "Loại chứng chỉ" },
  { key: "position", label: "Vị trí" },
  { key: "reason", label: "Lý do" },
  { key: "cause", label: "Nguyên nhân" },
  { key: "unit", label: "Đơn vị tính" },
];

const demoData: Record<string, Array<{ code: string; name: string; desc: string; active: boolean }>> = {
  field: [
    { code: "LV01", name: "Công nghệ thông tin", desc: "Phần mềm, hạ tầng CNTT", active: true },
    { code: "LV02", name: "Viễn thông", desc: "Mạng, truyền dẫn", active: true },
    { code: "LV03", name: "An toàn thông tin", desc: "Bảo mật, giám sát", active: true },
    { code: "LV04", name: "Tư vấn", desc: "Tư vấn kỹ thuật, quản lý", active: false },
  ],
  region: [
    { code: "KV01", name: "Miền Bắc", desc: "Hà Nội và các tỉnh phía Bắc", active: true },
    { code: "KV02", name: "Miền Trung", desc: "Đà Nẵng và các tỉnh miền Trung", active: true },
    { code: "KV03", name: "Miền Nam", desc: "TP.HCM và các tỉnh phía Nam", active: true },
  ],
  method: [
    { code: "HT01", name: "Đấu thầu rộng rãi", desc: "Mở cho tất cả nhà thầu", active: true },
    { code: "HT02", name: "Đấu thầu hạn chế", desc: "Chỉ mời nhà thầu đủ điều kiện", active: true },
    { code: "HT03", name: "Chỉ định thầu", desc: "Chỉ định trực tiếp", active: true },
    { code: "HT04", name: "Chào hàng cạnh tranh", desc: "Gói thầu giá trị nhỏ", active: false },
  ],
  cert: [
    { code: "CC01", name: "ISO 9001", desc: "Hệ thống quản lý chất lượng", active: true },
    { code: "CC02", name: "ISO 27001", desc: "An toàn thông tin", active: true },
    { code: "CC03", name: "CMMI Level 3", desc: "Quy trình phát triển phần mềm", active: true },
  ],
  position: [
    { code: "VT01", name: "Giám đốc dự án", desc: "Quản lý toàn bộ dự án", active: true },
    { code: "VT02", name: "Kỹ sư hệ thống", desc: "Thiết kế và triển khai", active: true },
    { code: "VT03", name: "Chuyên gia tư vấn", desc: "Tư vấn kỹ thuật", active: true },
  ],
  reason: [
    { code: "LD01", name: "Giá tốt nhất", desc: "Giá dự thầu thấp nhất", active: true },
    { code: "LD02", name: "Kỹ thuật cao", desc: "Điểm kỹ thuật cao nhất", active: true },
    { code: "LD03", name: "Thiếu hồ sơ", desc: "Hồ sơ không đầy đủ", active: true },
  ],
  cause: [
    { code: "NN01", name: "Giá cao", desc: "Giá dự thầu vượt giá gói thầu", active: true },
    { code: "NN02", name: "Thiếu kinh nghiệm", desc: "Chưa có HĐ tương tự", active: true },
    { code: "NN03", name: "Hồ sơ lỗi", desc: "Sai sót trong hồ sơ dự thầu", active: true },
  ],
  unit: [
    { code: "DV01", name: "Bộ", desc: "Bộ thiết bị / giải pháp", active: true },
    { code: "DV02", name: "Giờ công", desc: "Giờ lao động", active: true },
    { code: "DV03", name: "Tháng", desc: "Tháng dịch vụ", active: true },
    { code: "DV04", name: "Thiết bị", desc: "Đơn vị thiết bị", active: true },
  ],
};

export default function CategoriesPage() {
  const [activeTab, setActiveTab] = useState("field");
  const items = demoData[activeTab] || [];

  return (
    <div className="flex flex-col gap-[14px]">
      <div>
        <h1>Danh mục dùng chung</h1>
        <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
          Quản lý các danh mục dùng chung trong hệ thống.
        </p>
      </div>

      <div className="inline-flex gap-[3px] bg-[var(--bf-card)] rounded-full p-1 max-w-full overflow-x-auto" style={{ scrollbarWidth: "none" }}>
        {categoryTypes.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`flex-shrink-0 whitespace-nowrap px-4 py-2 rounded-full font-semibold text-[13px] transition-all duration-200 flex items-center gap-1.5 ${
              activeTab === tab.key
                ? "bg-[var(--bf-g)] text-white"
                : "text-[var(--bf-ink2)] hover:bg-[var(--bf-inv)] hover:text-white"
            }`}
          >
            <Tag className="size-3.5" />
            {tab.label}
          </button>
        ))}
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <Paginated items={items} resetKey={activeTab}>
          {(rows) => (
            <div className="overflow-x-auto -mx-2">
              <table className="w-full border-collapse">
                <thead>
                  <tr>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Mã</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Tên</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Mô tả</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px]">Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((item) => (
                    <tr key={item.code} className="group">
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-mono text-[12px] font-medium rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {item.code}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {item.name}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {item.desc}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <span className={`inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap ${
                          item.active ? "bg-[var(--bf-g2)] text-[var(--bf-gd)]" : "bg-[var(--bf-redbg)] text-[var(--bf-redt)]"
                        }`}>
                          {item.active ? "Bật" : "Tắt"}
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
