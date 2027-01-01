"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MoreVertical, Pencil, Trash2 } from "lucide-react";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import apiClient from "@/lib/api-client";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";

export type CapabilityKind = "contracts" | "personnel" | "financials" | "certifications" | "partners" | "equipment";

/** Mọi trường trong form đều bắt buộc. "money" nhập theo tỷ đồng, lưu theo đồng. "list" nhập cách nhau bằng dấu phẩy. */
type FieldType = "text" | "number" | "money" | "date" | "textarea" | "bool" | "list" | "select";

interface Field {
  key: string;
  label: string;
  type?: FieldType;
  wide?: boolean;
  options?: [value: string, label: string][];
}

export type CapabilityItem = { id: string } & Record<string, unknown>;

export const CAPABILITY: Record<CapabilityKind, { label: string; nameField: string; fields: Field[] }> = {
  contracts: {
    label: "hợp đồng",
    nameField: "contract_name",
    fields: [
      { key: "contract_name", label: "Tên hợp đồng", wide: true },
      { key: "contract_number", label: "Số hợp đồng" },
      { key: "client_name", label: "Chủ đầu tư" },
      { key: "contract_value", label: "Giá trị (tỷ đồng)", type: "money" },
      { key: "status", label: "Trạng thái", type: "select", options: [["completed", "Đã nghiệm thu"], ["in_progress", "Đang thực hiện"]] },
      { key: "signed_date", label: "Ngày ký", type: "date" },
      { key: "completion_date", label: "Ngày nghiệm thu", type: "date" },
      { key: "scope", label: "Phạm vi công việc", type: "textarea", wide: true },
      { key: "acceptance_note", label: "Biên bản nghiệm thu", wide: true },
      { key: "relevant_keywords", label: "Từ khoá liên quan", type: "list", wide: true },
    ],
  },
  personnel: {
    label: "nhân sự",
    nameField: "full_name",
    fields: [
      { key: "full_name", label: "Họ và tên" },
      { key: "position", label: "Vị trí" },
      { key: "years_experience", label: "Số năm kinh nghiệm", type: "number" },
      { key: "availability", label: "Trạng thái", type: "select", options: [["available", "Sẵn sàng"], ["busy", "Đang bận"]] },
      { key: "education", label: "Học vấn", wide: true },
      { key: "certifications", label: "Chứng chỉ", type: "list", wide: true },
      { key: "description", label: "Mô tả kinh nghiệm", type: "textarea", wide: true },
    ],
  },
  financials: {
    label: "báo cáo tài chính",
    nameField: "year",
    fields: [
      { key: "year", label: "Năm báo cáo", type: "number" },
      { key: "revenue", label: "Doanh thu (tỷ đồng)", type: "money" },
      { key: "profit", label: "Lợi nhuận trước thuế (tỷ đồng)", type: "money" },
      { key: "equity", label: "Vốn chủ sở hữu (tỷ đồng)", type: "money" },
      { key: "total_assets", label: "Tổng tài sản (tỷ đồng)", type: "money" },
      { key: "credit_line", label: "Hạn mức tín dụng (tỷ đồng)", type: "money" },
      { key: "auditor", label: "Đơn vị kiểm toán" },
      { key: "audited", label: "Đã kiểm toán", type: "bool" },
    ],
  },
  certifications: {
    label: "chứng chỉ",
    nameField: "cert_name",
    fields: [
      { key: "cert_name", label: "Tên chứng chỉ", wide: true },
      { key: "issuer", label: "Tổ chức cấp" },
      { key: "status", label: "Hiệu lực", type: "select", options: [["valid", "Còn hiệu lực"], ["expired", "Hết hạn"]] },
      { key: "issue_date", label: "Ngày cấp", type: "date" },
      { key: "expiry_date", label: "Ngày hết hạn", type: "date" },
      { key: "scope", label: "Phạm vi chứng nhận", type: "textarea", wide: true },
      { key: "description", label: "Ghi chú", type: "textarea", wide: true },
    ],
  },
  partners: {
    label: "đối tác",
    nameField: "partner_name",
    fields: [
      { key: "partner_name", label: "Tên đối tác", wide: true },
      { key: "partnership_type", label: "Loại quan hệ" },
      { key: "cooperation_since", label: "Hợp tác từ" },
      { key: "capability", label: "Năng lực chính", type: "textarea", wide: true },
      { key: "cooperation_history", label: "Lịch sử hợp tác", type: "textarea", wide: true },
      { key: "description", label: "Ghi chú", type: "textarea", wide: true },
    ],
  },
  equipment: {
    label: "thiết bị",
    nameField: "equipment_name",
    fields: [
      { key: "equipment_name", label: "Tên thiết bị", wide: true },
      { key: "quantity", label: "Số lượng", type: "number" },
      { key: "status_label", label: "Tình trạng" },
      { key: "description", label: "Mô tả", type: "textarea", wide: true },
    ],
  },
};

const BILLION = 1_000_000_000;

function toInput(field: Field, value: unknown): string {
  if (value == null) return "";
  if (field.type === "money") return String(Number(value) / BILLION);
  if (field.type === "list") return (value as string[]).join(", ");
  return String(value);
}

function fromInput(field: Field, value: string): unknown {
  if (field.type === "bool") return value === "true";
  const text = value.trim();
  if (!text) return null;
  if (field.type === "number") return Number(text);
  if (field.type === "money") return Math.round(Number(text) * BILLION);
  if (field.type === "list") return text.split(",").map((s) => s.trim()).filter(Boolean);
  return text;
}

export const BUTTON_PRIMARY =
  "inline-flex items-center justify-center gap-2 min-h-[38px] px-4 rounded-full font-bold text-[13px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all cursor-pointer disabled:opacity-45";
const BUTTON_PLAIN =
  "inline-flex items-center justify-center gap-2 min-h-[38px] px-4 rounded-full font-bold text-[13px] shadow-[inset_0_0_0_1.3px_var(--bf-n2)] hover:bg-[var(--bf-inv)] hover:text-white hover:shadow-none transition-all cursor-pointer";
const INPUT_CLS =
  "w-full min-h-[40px] rounded-[12px] bg-[var(--bf-soft)] border-[1.5px] border-transparent px-3 py-2 font-medium outline-none focus:border-[var(--bf-ink)]";

function EntityForm({ fields, item, submit, refresh, onClose }: {
  fields: Field[];
  item?: Record<string, unknown>;
  submit: (body: Record<string, unknown>) => Promise<unknown>;
  refresh: () => void;
  onClose: () => void;
}) {
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(fields.map((f) => [f.key, toInput(f, item?.[f.key] ?? (f.type === "select" ? f.options?.[0][0] : f.type === "bool" ? false : null))])),
  );

  const save = useMutation({
    mutationFn: async () => submit(Object.fromEntries(fields.map((f) => [f.key, fromInput(f, values[f.key])]))),
    onSuccess: () => {
      refresh();
      onClose();
    },
  });

  return (
    <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-h-[60vh] overflow-y-auto pr-1">
        {fields.map((f) => {
          const common = {
            className: INPUT_CLS,
            value: values[f.key],
            required: true,
            onChange: (e: { target: { value: string } }) => setValues((prev) => ({ ...prev, [f.key]: e.target.value })),
          };
          return (
            <label key={f.key} className={`flex flex-col gap-1 font-semibold text-[13px] ${f.wide ? "sm:col-span-2" : ""}`}>
              <span>{f.label} <span className="text-[var(--bf-red)]" aria-hidden>*</span></span>
              {f.type === "textarea" ? <textarea rows={3} {...common} />
                : f.type === "select" || f.type === "bool" ? (
                  <select {...common}>
                    {f.type === "bool" && <option value="false">Không</option>}
                    {f.type === "bool" && <option value="true">Có</option>}
                    {f.options?.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                  </select>
                ) : (
                  <input
                    type={f.type === "date" ? "date" : f.type === "number" || f.type === "money" ? "number" : "text"}
                    step={f.type === "money" ? "any" : undefined}
                    placeholder={f.type === "list" ? "Cách nhau bằng dấu phẩy" : undefined}
                    {...common}
                  />
                )}
            </label>
          );
        })}
      </div>
      {save.isError && (
        <p className="text-[12.5px] font-bold text-[var(--bf-redt)]">
          {(save.error as { response?: { data?: { detail?: string } } }).response?.data?.detail ?? "Không lưu được."}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <button type="button" onClick={onClose} className={BUTTON_PLAIN}>Huỷ</button>
        <button type="submit" disabled={save.isPending} className={BUTTON_PRIMARY}>
          {save.isPending ? "Đang lưu…" : "Lưu"}
        </button>
      </div>
    </form>
  );
}

/** Hộp thoại thêm mới (không có `item`) hoặc chỉnh sửa một mục. */
export function CapabilityDialog({ open, onClose, companyId, kind, item }: {
  open: boolean; onClose: () => void; companyId: string; kind: CapabilityKind; item?: CapabilityItem;
}) {
  const queryClient = useQueryClient();
  return (
    <Dialog open={open} onOpenChange={(next) => !next && onClose()}>
      <DialogContent className="sm:max-w-xl">
        <DialogTitle>{item ? "Chỉnh sửa" : "Thêm"} {CAPABILITY[kind].label}</DialogTitle>
        {open && (
          <EntityForm
            fields={CAPABILITY[kind].fields}
            item={item}
            submit={(body) => {
              const base = `/companies/${companyId}/items/${kind}`;
              return item ? apiClient.put(`${base}/${item.id}`, body) : apiClient.post(base, body);
            }}
            refresh={() => queryClient.invalidateQueries({ queryKey: ["company-capabilities", companyId] })}
            onClose={onClose}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

const COMPANY_FIELDS: Field[] = [
  { key: "name", label: "Tên doanh nghiệp", wide: true },
  { key: "short_name", label: "Tên viết tắt" },
  { key: "tax_code", label: "Mã số thuế" },
  { key: "representative", label: "Người đại diện" },
  { key: "representative_title", label: "Chức danh" },
  { key: "charter_capital", label: "Vốn điều lệ (tỷ đồng)", type: "money" },
  { key: "established_date", label: "Ngày thành lập", type: "date" },
  { key: "parent_company", label: "Công ty mẹ", wide: true },
  { key: "industry", label: "Lĩnh vực", type: "list", wide: true },
  { key: "address", label: "Địa chỉ", wide: true },
  { key: "phone", label: "Điện thoại" },
  { key: "email", label: "Email" },
  { key: "website", label: "Website", wide: true },
  { key: "description", label: "Giới thiệu", type: "textarea", wide: true },
];

export function CompanyDialog({ open, onClose, company }: {
  open: boolean; onClose: () => void; company: { id: string };
}) {
  const queryClient = useQueryClient();
  return (
    <Dialog open={open} onOpenChange={(next) => !next && onClose()}>
      <DialogContent className="sm:max-w-xl">
        <DialogTitle>Cập nhật thông tin doanh nghiệp</DialogTitle>
        {open && (
          <EntityForm
            fields={COMPANY_FIELDS}
            item={company}
            submit={(body) => apiClient.put(`/companies/${company.id}`, body)}
            refresh={() => {
              queryClient.invalidateQueries({ queryKey: ["company-capabilities", company.id] });
              queryClient.invalidateQueries({ queryKey: ["companies"] });
            }}
            onClose={onClose}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

/** Nút 3 chấm của một dòng: sửa hoặc xoá. */
export function CapabilityActions({ companyId, kind, id, name }: {
  companyId: string; kind: CapabilityKind; id: string; name: string;
}) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const url = `/companies/${companyId}/items/${kind}/${id}`;

  // Danh sách không trả đủ mọi trường, nên lấy riêng mục này trước khi sửa để không ghi đè mất dữ liệu.
  const itemQuery = useQuery<CapabilityItem>({
    queryKey: ["capability-item", kind, id],
    queryFn: async () => (await apiClient.get(url)).data,
    enabled: editing,
    gcTime: 0,
  });

  const remove = useMutation({
    mutationFn: async () => apiClient.delete(url),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["company-capabilities", companyId] }),
    onError: () => alert("Không xoá được."),
  });

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger aria-label={`Thao tác với ${name}`} className="size-[30px] rounded-full grid place-items-center ml-auto hover:bg-[var(--bf-n1)] cursor-pointer">
          <MoreVertical className="size-[16px]" />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-36">
          <DropdownMenuItem onClick={() => setEditing(true)}>
            <Pencil /> Sửa
          </DropdownMenuItem>
          <DropdownMenuItem
            variant="destructive"
            onClick={() => { if (confirm(`Xoá ${CAPABILITY[kind].label} "${name}"?`)) remove.mutate(); }}
          >
            <Trash2 /> Xoá
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      {itemQuery.data && (
        <CapabilityDialog open={editing} onClose={() => setEditing(false)} companyId={companyId} kind={kind} item={itemQuery.data} />
      )}
    </>
  );
}
