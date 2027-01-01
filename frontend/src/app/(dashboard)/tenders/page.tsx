"use client";

import { useState, useRef } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import apiClient from "@/lib/api-client";
import {
  Loader2,
  Search,
  Plus,
  Upload,
  FileText,
  CheckCircle2,
  X,
  ChevronDown,
} from "lucide-react";
import Link from "next/link";
import { Paginated } from "@/components/paginated";

interface TenderItem {
  id: string;
  title: string;
  tender_code: string | null;
  estimated_value: number | null;
  procuring_entity: string | null;
  submission_deadline: string | null;
  status: string;
  win_probability: number | null;
  created_at: string;
}

function formatCurrency(value: number | null): string {
  if (!value) return "\u2014";
  if (value >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(1)} tỷ`;
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(0)} triệu`;
  return value.toLocaleString("vi-VN");
}

function formatDate(iso: string | null): string {
  if (!iso) return "\u2014";
  return new Date(iso).toLocaleDateString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

const STATUS_MAP: Record<string, { label: string; cls: string }> = {
  open: { label: "Đang mở", cls: "bg-[var(--bf-g2)] text-[var(--bf-gd)]" },
  draft: { label: "Nháp", cls: "bg-[var(--bf-n1)] text-[var(--bf-n1t)]" },
  analyzing: { label: "Đang phân tích", cls: "bg-[var(--bf-g2)] text-[var(--bf-gd)]" },
  analyzed: { label: "Đã phân tích", cls: "bg-[var(--bf-vibg)] text-[var(--bf-vit)]" },
  matched: { label: "Đã matching", cls: "bg-[var(--bf-vibg)] text-[var(--bf-vit)]" },
  bid: { label: "Tham gia", cls: "bg-[var(--bf-g2)] text-[var(--bf-gd)]" },
  no_bid: { label: "Không tham gia", cls: "bg-[var(--bf-redbg)] text-[var(--bf-redt)]" },
  won: { label: "Trúng thầu", cls: "bg-[var(--bf-ambg)] text-[var(--bf-amt)]" },
  lost: { label: "Trượt thầu", cls: "bg-[var(--bf-redbg)] text-[var(--bf-redt)]" },
  matching: { label: "Đang matching", cls: "bg-[var(--bf-n1)] text-[var(--bf-n1t)]" },
  preparing: { label: "Đang chuẩn bị", cls: "bg-[var(--bf-n1)] text-[var(--bf-n1t)]" },
  submitted: { label: "Đã nộp", cls: "bg-[var(--bf-n1)] text-[var(--bf-n1t)]" },
  cancelled: { label: "Đã huỷ", cls: "bg-[var(--bf-n1)] text-[var(--bf-n1t)]" },
  expired: { label: "Hết hạn", cls: "bg-[var(--bf-n1)] text-[var(--bf-n1t)]" },
};

function statusTag(status: string) {
  const cfg = STATUS_MAP[status?.toLowerCase()] || { label: status, cls: "bg-[var(--bf-n1)] text-[var(--bf-n1t)]" };
  return (
    <span className={`inline-flex items-center gap-1 text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap ${cfg.cls}`}>
      {cfg.label}
    </span>
  );
}

const DAY_MS = 86_400_000;

type FilterOption = { value: string; label: string; match: (t: TenderItem) => boolean };

function daysUntil(iso: string): number {
  return (new Date(iso).getTime() - Date.now()) / DAY_MS;
}

const DEADLINE_OPTIONS: FilterOption[] = [
  { value: "7d", label: "Còn hạn trong 7 ngày", match: (t) => !!t.submission_deadline && daysUntil(t.submission_deadline) >= 0 && daysUntil(t.submission_deadline) <= 7 },
  { value: "30d", label: "Còn hạn trong 30 ngày", match: (t) => !!t.submission_deadline && daysUntil(t.submission_deadline) >= 0 && daysUntil(t.submission_deadline) <= 30 },
  { value: "expired", label: "Đã quá hạn", match: (t) => !!t.submission_deadline && daysUntil(t.submission_deadline) < 0 },
  { value: "none", label: "Chưa có hạn nộp", match: (t) => !t.submission_deadline },
];

const VALUE_OPTIONS: FilterOption[] = [
  { value: "lt1", label: "Dưới 1 tỷ", match: (t) => !!t.estimated_value && t.estimated_value < 1e9 },
  { value: "1to10", label: "1 – dưới 10 tỷ", match: (t) => !!t.estimated_value && t.estimated_value >= 1e9 && t.estimated_value < 10e9 },
  { value: "10to50", label: "10 – dưới 50 tỷ", match: (t) => !!t.estimated_value && t.estimated_value >= 10e9 && t.estimated_value < 50e9 },
  { value: "gte50", label: "Từ 50 tỷ", match: (t) => !!t.estimated_value && t.estimated_value >= 50e9 },
  { value: "none", label: "Chưa có giá trị", match: (t) => !t.estimated_value },
];

const UPLOADED_OPTIONS: FilterOption[] = [
  { value: "today", label: "Hôm nay", match: (t) => new Date(t.created_at).toDateString() === new Date().toDateString() },
  { value: "7d", label: "7 ngày qua", match: (t) => daysUntil(t.created_at) >= -7 },
  { value: "30d", label: "30 ngày qua", match: (t) => daysUntil(t.created_at) >= -30 },
  { value: "90d", label: "90 ngày qua", match: (t) => daysUntil(t.created_at) >= -90 },
];

function matchesOption(options: FilterOption[], value: string, t: TenderItem): boolean {
  return options.find((o) => o.value === value)?.match(t) ?? true;
}

function FilterSelect({ label, value, options, onChange }: {
  label: string;
  value: string;
  options: { value: string; label: string }[];
  onChange: (value: string) => void;
}) {
  return (
    <div className="relative">
      <select
        aria-label={label}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={`h-[42px] appearance-none rounded-full pl-[16px] pr-[38px] font-medium text-[13px] outline-none cursor-pointer border-[1.5px] bg-[var(--bf-soft)] focus:border-[var(--bf-ink)] ${value ? "border-[var(--bf-ink)]" : "border-transparent"}`}
      >
        <option value="">{label}: Tất cả</option>
        {options.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
      <ChevronDown aria-hidden className="pointer-events-none absolute right-[14px] top-1/2 -translate-y-1/2 size-[15px] text-[var(--bf-ink3)]" />
    </div>
  );
}

const NO_FILTERS = { status: "", deadline: "", value: "", uploaded: "" };

function UploadTenderDialog() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [step, setStep] = useState<"form" | "uploading" | "done">("form");
  const [uploadProgress, setUploadProgress] = useState("");
  const [createdId, setCreatedId] = useState<string | null>(null);

  const createMutation = useMutation({
    mutationFn: async () => {
      const firstName = files[0]?.name?.replace(/\.(pdf|docx?)$/i, "") || "Gói thầu mới";
      const { data: tender } = await apiClient.post("/tenders", {
        title: title || firstName,
      });
      // Upload all files
      for (let i = 0; i < files.length; i++) {
        setUploadProgress(`Đang tải file ${i + 1}/${files.length}: ${files[i].name}`);
        const formData = new FormData();
        formData.append("file", files[i]);
        await apiClient.post(`/tenders/${tender.id}/upload`, formData, {
          headers: { "Content-Type": "multipart/form-data" },
        });
      }
      // Auto-trigger AI analysis
      setUploadProgress("Đang khởi chạy AI phân tích...");
      try {
        await apiClient.post(`/tenders/${tender.id}/analyze`);
      } catch {
        // Ignore analyze errors (e.g. rate limit) — user can retry manually
      }
      return tender;
    },
    onSuccess: (tender) => {
      setCreatedId(tender.id);
      setStep("done");
      queryClient.invalidateQueries({ queryKey: ["tenders"] });
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } }; message?: string })?.response?.data?.detail
        || (err as { message?: string })?.message || "Lỗi tải lên";
      setStep("form");
      alert(msg);
    },
  });

  function handleSubmit() {
    if (files.length === 0) return;
    setStep("uploading");
    createMutation.mutate();
  }

  function handleClose() {
    setOpen(false);
    setTitle("");
    setFiles([]);
    setStep("form");
    setCreatedId(null);
    setUploadProgress("");
  }

  const isPickingFile = useRef(false);

  function handleFileSelect(selected: FileList | null) {
    if (!selected || selected.length === 0) return;
    const newFiles = Array.from(selected);
    setFiles((prev) => [...prev, ...newFiles]);
  }

  function removeFile(index: number) {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  }

  function handleOpenTender() {
    if (createdId) {
      router.push(`/tenders/${createdId}`);
      handleClose();
    }
  }

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all duration-200 active:scale-[0.96] cursor-pointer"
      >
        <Plus className="size-[18px]" />
        Thêm gói thầu
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={() => { if (!isPickingFile.current) handleClose(); }}>
          <div className="bg-[var(--bf-card)] rounded-[26px] p-[26px] w-full max-w-md shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-[17px] font-bold tracking-[-0.015em]">
                {step === "done" ? "Tải lên thành công" : "Thêm gói thầu mới"}
              </h2>
              <button onClick={handleClose} className="w-[30px] h-[30px] rounded-full grid place-items-center hover:bg-[var(--bf-soft)] text-[var(--bf-ink3)] cursor-pointer">
                <X className="size-[16px]" />
              </button>
            </div>

        {step === "form" && (
          <div className="flex flex-col gap-4 pt-2">
            <div className="flex flex-col gap-[7px]">
              <label className="flex items-center gap-[6px] font-semibold text-[13px]">
                Tên gói thầu <span className="text-[var(--bf-ink3)] font-medium">(tùy chọn)</span>
              </label>
              <input
                className="w-full min-h-[44px] rounded-[var(--bf-r2)] bg-[var(--bf-soft)] border-[1.5px] border-transparent px-[14px] py-[10px] font-medium outline-none transition-all hover:border-[var(--bf-n2)] focus:border-[var(--bf-ink)] focus:bg-[var(--bf-card)]"
                placeholder="AI sẽ tự trích xuất từ PDF"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </div>

            <div className="flex flex-col gap-[7px]">
              <label className="flex items-center gap-[6px] font-semibold text-[13px]">
                File HSMT (PDF) <span className="text-[var(--bf-red)] font-extrabold" style={{ fontStyle: "normal" }}>*</span>
                <span className="text-[var(--bf-ink3)] font-medium ml-1">Có thể chọn nhiều file</span>
              </label>

              {/* File list */}
              {files.length > 0 && (
                <div className="space-y-1.5 mb-1">
                  {files.map((f, i) => (
                    <div key={i} className="flex items-center gap-2 bg-[var(--bf-soft)] rounded-[10px] px-3 py-2">
                      <FileText className="size-4 text-[var(--bf-red)] shrink-0" />
                      <span className="text-[12.5px] font-medium flex-1 truncate">{f.name}</span>
                      <span className="text-[11px] text-[var(--bf-ink3)] font-medium shrink-0">{(f.size / 1024 / 1024).toFixed(1)} MB</span>
                      <button
                        onClick={() => removeFile(i)}
                        className="text-[var(--bf-ink3)] hover:text-[var(--bf-red)] transition-colors cursor-pointer"
                      >
                        <span className="text-[14px] font-bold">&times;</span>
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {/* Drop zone */}
              <button
                type="button"
                className="border-[1.6px] border-dashed border-[var(--bf-n2)] rounded-[18px] p-[18px] text-center w-full font-semibold transition-all hover:bg-[var(--bf-inv)] hover:text-white hover:border-[var(--bf-ink)] cursor-pointer"
                onClick={() => { isPickingFile.current = true; fileRef.current?.click(); }}
              >
                <Upload className="size-6 text-[var(--bf-ink3)] mx-auto mb-1.5" />
                <span className="block text-[13px]">
                  {files.length > 0 ? "Thêm file khác" : "Kéo thả hoặc nhấn để chọn file PDF"}
                </span>
                <small className="block font-medium opacity-70 text-[12px]">PDF, DOCX - Tối đa 50MB/file</small>
              </button>
              <input
                ref={fileRef}
                type="file"
                accept=".pdf,.docx,.doc"
                multiple
                className="hidden"
                onChange={(e) => {
                  handleFileSelect(e.target.files);
                  setTimeout(() => { e.target.value = ""; isPickingFile.current = false; }, 100);
                }}
              />
            </div>

            <button
              type="button"
              onClick={(e) => { e.preventDefault(); e.stopPropagation(); handleSubmit(); }}
              disabled={files.length === 0 || createMutation.isPending}
              className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all duration-200 active:scale-[0.96] disabled:opacity-45 disabled:pointer-events-none w-full cursor-pointer"
            >
              {createMutation.isPending ? <Loader2 className="size-[18px] animate-spin" /> : <Upload className="size-[18px]" />}
              {createMutation.isPending ? "Đang tải lên..." : `Tải lên ${files.length > 1 ? `${files.length} file ` : ""}và phân tích`}
            </button>
          </div>
        )}

        {step === "uploading" && (
          <div className="flex flex-col items-center gap-3 py-8">
            <Loader2 className="size-8 animate-spin text-[var(--bf-g)]" />
            <p className="text-sm font-semibold">Đang tải lên và lưu trữ...</p>
            <p className="text-[12.5px] text-[var(--bf-ink3)] font-medium">{uploadProgress || `${files.length} file`}</p>
          </div>
        )}

        {step === "done" && (
          <div className="flex flex-col items-center gap-3 py-6">
            <div className="w-12 h-12 rounded-full bg-[var(--bf-g2)] grid place-items-center">
              <CheckCircle2 className="size-6 text-[var(--bf-g)]" />
            </div>
            <p className="text-sm font-semibold">Tải lên thành công!</p>
            <p className="text-[12.5px] text-[var(--bf-ink3)] text-center font-medium">
              AI đang phân tích hồ sơ. Nhấn &quot;Mở gói thầu&quot; để theo dõi tiến độ.
            </p>
            <div className="flex gap-2 w-full mt-2">
              <button
                onClick={handleClose}
                className="flex-1 inline-flex items-center justify-center min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-card)] text-[var(--bf-ink)] shadow-[inset_0_0_0_1.3px_var(--bf-n2)] hover:bg-[var(--bf-inv)] hover:text-white hover:shadow-none transition-all"
              >
                Đóng
              </button>
              <button
                onClick={handleOpenTender}
                className="flex-1 inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all"
              >
                <FileText className="size-[16px]" />
                Mở gói thầu
              </button>
            </div>
          </div>
        )}
          </div>
        </div>
      )}
    </>
  );
}

export default function TendersPage() {
  const [searchText, setSearchText] = useState("");
  const [filters, setFilters] = useState(NO_FILTERS);
  const { data: tenders, isLoading, isError } = useQuery<TenderItem[]>({
    queryKey: ["tenders", { pageSize: 100 }],
    queryFn: async () => {
      const { data } = await apiClient.get("/tenders", { params: { page_size: 100 } });
      return data;
    },
  });

  const query = searchText.toLowerCase();
  const filtered = tenders?.filter(t =>
    (!query || t.title.toLowerCase().includes(query) || !!t.procuring_entity?.toLowerCase().includes(query)) &&
    (!filters.status || t.status?.toLowerCase() === filters.status) &&
    matchesOption(DEADLINE_OPTIONS, filters.deadline, t) &&
    matchesOption(VALUE_OPTIONS, filters.value, t) &&
    matchesOption(UPLOADED_OPTIONS, filters.uploaded, t)
  );
  const statusOptions = Array.from(new Set(tenders?.map(t => t.status?.toLowerCase()).filter(Boolean)))
    .map(value => ({ value, label: STATUS_MAP[value]?.label ?? value }));
  const hasFilters = Object.values(filters).some(Boolean);
  const setFilter = (key: keyof typeof NO_FILTERS) => (value: string) =>
    setFilters(prev => ({ ...prev, [key]: value }));

  return (
    <div className="flex flex-col gap-[14px]">
      {/* Header */}
      <div className="flex items-end gap-[14px] flex-wrap">
        <div className="flex-1 min-w-[280px]">
          <h1>Danh sách gói thầu</h1>
          <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
            Quản lý và theo dõi các gói thầu đang mở.
          </p>
        </div>
        <div className="flex gap-2 flex-wrap">
          <UploadTenderDialog />
        </div>
      </div>

      {/* Stats */}
      {tenders && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-[14px]">
          {[
            { label: "Tổng gói thầu", value: tenders.length },
            { label: "Tổng giá trị", value: formatCurrency(tenders.reduce((sum, t) => sum + (t.estimated_value || 0), 0)) },
            { label: "Đang mở", value: tenders.filter(t => t.status?.toLowerCase() === "open").length },
            { label: "Chủ đầu tư", value: new Set(tenders.map(t => t.procuring_entity).filter(Boolean)).size },
          ].map((kpi) => (
            <div key={kpi.label} className="bg-[var(--bf-card)] rounded-[22px] p-[18px] transition-all duration-250 hover:bg-[var(--bf-inv)] hover:text-white">
              <span className="font-semibold text-[13px] opacity-75">{kpi.label}</span>
              <strong className="block text-[30px] font-semibold tracking-[-0.04em] my-1 leading-[1.15]">{kpi.value}</strong>
            </div>
          ))}
        </div>
      )}

      {/* Table */}
      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <header className="flex items-center gap-2 mb-[14px] flex-wrap">
          <FilterSelect label="Hạn nộp" value={filters.deadline} options={DEADLINE_OPTIONS} onChange={setFilter("deadline")} />
          <FilterSelect label="Giá trị" value={filters.value} options={VALUE_OPTIONS} onChange={setFilter("value")} />
          <FilterSelect label="Trạng thái" value={filters.status} options={statusOptions} onChange={setFilter("status")} />
          <FilterSelect label="Ngày tải lên" value={filters.uploaded} options={UPLOADED_OPTIONS} onChange={setFilter("uploaded")} />
          {hasFilters && (
            <button
              type="button"
              onClick={() => setFilters(NO_FILTERS)}
              className="inline-flex items-center gap-1 h-[42px] px-2 font-bold text-[13px] text-[var(--bf-ink3)] hover:text-[var(--bf-ink)] cursor-pointer"
            >
              <X className="size-[14px]" />
              Xoá lọc
            </button>
          )}
          <div className="flex-1" />
          {/* Search within table */}
          <div className="max-w-[320px] flex items-center gap-2 bg-[var(--bf-soft)] rounded-full px-[14px] h-[42px] flex-1">
            <Search className="size-[18px] text-[var(--bf-ink3)] flex-shrink-0" />
            <input
              className="border-0 bg-transparent outline-none w-full font-medium text-[13px]"
              placeholder="Tìm kiếm..."
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
            />
          </div>
        </header>

        {isLoading && (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="size-6 animate-spin text-[var(--bf-ink3)]" />
          </div>
        )}
        {isError && (
          <div className="flex items-center justify-center py-12 text-[var(--bf-redt)]">
            Không thể tải danh sách gói thầu.
          </div>
        )}
        {filtered && filtered.length === 0 && !isLoading && (
          <div className="text-center py-[44px] px-5">
            <div className="bf-orb mx-auto mb-4" />
            <h2 className="text-[17px] font-bold tracking-[-0.015em] mb-[6px]">{tenders?.length ? "Không có gói thầu phù hợp" : "Chưa có gói thầu nào"}</h2>
            <p className="text-[var(--bf-ink2)] max-w-[46ch] mx-auto mb-[18px]">{tenders?.length ? "Thử đổi bộ lọc hoặc từ khoá tìm kiếm." : "Tải lên hồ sơ mời thầu để bắt đầu."}</p>
          </div>
        )}
        {filtered && filtered.length > 0 && (
          <Paginated items={filtered} resetKey={searchText + JSON.stringify(filters)}>
            {(rows) => (
              <div className="overflow-x-auto -mx-2">
                <table className="w-full border-collapse">
                  <thead>
                    <tr>
                      <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Mã TBMT</th>
                      <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Tên gói thầu</th>
                      <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Chủ đầu tư</th>
                      <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Giá trị</th>
                      <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Hạn nộp</th>
                      <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Trạng thái</th>
                      <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] ">Điều kiện dự thầu</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((t) => (
                      <tr key={t.id} className="cursor-pointer group" onClick={() => window.location.href = `/tenders/${t.id}`}>
                        <td className="px-3 py-[13px] border-t border-[var(--bf-line)] font-mono text-[12px] font-medium rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                          {t.tender_code || "\u2014"}
                        </td>
                        <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] font-medium text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                          <Link href={`/tenders/${t.id}`} className="font-bold hover:underline">
                            {t.title}
                          </Link>
                        </td>
                        <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                          {t.procuring_entity || "\u2014"}
                        </td>
                        <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-right font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                          {formatCurrency(t.estimated_value)}
                        </td>
                        <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium group-hover:bg-[var(--bf-soft)] transition-colors">
                          {formatDate(t.submission_deadline)}
                        </td>
                        <td className="px-3 py-[13px] border-t border-[var(--bf-line)] group-hover:bg-[var(--bf-soft)] transition-colors">
                          {statusTag(t.status)}
                        </td>
                        <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-right rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                          {t.win_probability != null ? (
                            <span className="font-bold text-[var(--bf-gd)]">
                              {(t.win_probability * 100).toFixed(0)}%
                            </span>
                          ) : (
                            <span className="text-[var(--bf-ink3)] text-[12.5px] font-medium">Chưa đánh giá</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Paginated>
        )}
      </div>
    </div>
  );
}
