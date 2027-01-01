"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import apiClient from "@/lib/api-client";
import Link from "next/link";
import {
  Loader2,
  Eye,
  RotateCcw,
  XCircle,
  Filter,
  ChevronDown,
  ChevronUp,
  Trash2,
} from "lucide-react";

interface TenderManage {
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

interface TenderFull {
  id: string;
  status: string;
  decision: string | null;
  decision_reason: string | null;
}

const STATUS_MAP: Record<string, { label: string; cls: string }> = {
  draft: { label: "Nháp", cls: "bg-[var(--bf-n1)] text-[var(--bf-n1t)]" },
  open: { label: "Đang mở", cls: "bg-[var(--bf-g2)] text-[var(--bf-gd)]" },
  analyzing: { label: "Đang phân tích", cls: "bg-[var(--bf-g2)] text-[var(--bf-gd)]" },
  analyzed: { label: "Đã phân tích", cls: "bg-[var(--bf-vibg)] text-[var(--bf-vit)]" },
  no_bid: { label: "Bỏ theo dõi", cls: "bg-[var(--bf-redbg)] text-[var(--bf-redt)]" },
  bid: { label: "Tham gia", cls: "bg-[var(--bf-g2)] text-[var(--bf-gd)]" },
  preparing: { label: "Chuẩn bị HS", cls: "bg-[var(--bf-ambg)] text-[var(--bf-amt)]" },
  submitted: { label: "Đã nộp", cls: "bg-[var(--bf-vibg)] text-[var(--bf-vit)]" },
  won: { label: "Trúng thầu", cls: "bg-[var(--bf-g2)] text-[var(--bf-gd)]" },
  lost: { label: "Trượt thầu", cls: "bg-[var(--bf-redbg)] text-[var(--bf-redt)]" },
};

function statusTag(status: string) {
  const cfg = STATUS_MAP[status?.toLowerCase()] || { label: status, cls: "bg-[var(--bf-n1)] text-[var(--bf-n1t)]" };
  return (
    <span className={`inline-flex items-center text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap ${cfg.cls}`}>
      {cfg.label}
    </span>
  );
}

function fmt(val: number | null): string {
  if (!val) return "—";
  if (val >= 1e9) return `${(val / 1e9).toFixed(1)} tỷ`;
  if (val >= 1e6) return `${(val / 1e6).toFixed(0)} triệu`;
  return val.toLocaleString("vi-VN");
}

const STATUS_FILTERS = [
  { key: "all", label: "Tất cả" },
  { key: "active", label: "Đang theo dõi" },
  { key: "no_bid", label: "Đã bỏ theo dõi" },
  { key: "analyzed", label: "Đã phân tích" },
  { key: "open", label: "Đang mở" },
];

export default function TenderManagePage() {
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState("all");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const { data: tenders, isLoading } = useQuery<TenderManage[]>({
    queryKey: ["tenders-manage"],
    queryFn: async () => (await apiClient.get("/tenders?include_deactivated=true")).data,
  });

  const reactivateMutation = useMutation({
    mutationFn: async (tenderId: string) =>
      (await apiClient.post(`/tenders/${tenderId}/reactivate`)).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tenders-manage"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async (tenderId: string) =>
      await apiClient.delete(`/tenders/${tenderId}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tenders-manage"] });
      queryClient.invalidateQueries({ queryKey: ["tenders"] });
    },
  });

  // Fetch detail for expanded tender (to get decision_reason)
  const { data: expandedDetail } = useQuery<TenderFull>({
    queryKey: ["tender-detail", expandedId],
    queryFn: async () => (await apiClient.get(`/tenders/${expandedId}`)).data,
    enabled: !!expandedId,
  });

  const filtered = (tenders || []).filter((t) => {
    if (filter === "all") return true;
    if (filter === "active") return t.status?.toLowerCase() !== "no_bid";
    if (filter === "no_bid") return t.status?.toLowerCase() === "no_bid";
    return t.status?.toLowerCase() === filter;
  });

  const deactivatedCount = (tenders || []).filter((t) => t.status?.toLowerCase() === "no_bid").length;
  const activeCount = (tenders || []).length - deactivatedCount;

  return (
    <div className="flex flex-col gap-[14px]">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-[22px] font-bold tracking-[-0.02em]">Quản lý gói thầu</h1>
          <p className="text-[13px] text-[var(--bf-ink2)] font-medium mt-1">
            Theo dõi trạng thái, bỏ/khôi phục theo dõi các gói thầu.
          </p>
        </div>
        <div className="flex items-center gap-2 text-[13px] font-semibold">
          <span className="text-[var(--bf-gd)]">{activeCount} đang theo dõi</span>
          <span className="text-[var(--bf-n2)]">·</span>
          <span className="text-[var(--bf-redt)]">{deactivatedCount} đã bỏ</span>
        </div>
      </div>

      {/* Filters */}
      <div className="inline-flex gap-[3px] bg-[var(--bf-card)] rounded-full p-1 max-w-full overflow-x-auto" style={{ scrollbarWidth: "none" }}>
        {STATUS_FILTERS.map((f) => (
          <button
            key={f.key}
            onClick={() => setFilter(f.key)}
            className={`flex-shrink-0 whitespace-nowrap px-4 py-2 rounded-full font-semibold text-[13px] transition-all duration-200 cursor-pointer ${
              filter === f.key
                ? "bg-[var(--bf-g)] text-white"
                : "text-[var(--bf-ink2)] hover:bg-[var(--bf-inv)] hover:text-white"
            }`}
          >
            {f.label}
            {f.key === "no_bid" && deactivatedCount > 0 && (
              <span className="ml-1.5 text-[11px] font-bold bg-white/20 rounded-full px-1.5">{deactivatedCount}</span>
            )}
          </button>
        ))}
      </div>

      {/* Table */}
      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="size-5 animate-spin text-[var(--bf-ink3)]" />
          </div>
        ) : filtered.length === 0 ? (
          <div className="text-center py-12">
            <Filter className="size-8 mx-auto mb-3 text-[var(--bf-ink3)] opacity-40" />
            <p className="text-[14px] font-semibold text-[var(--bf-ink2)]">Không có gói thầu nào</p>
          </div>
        ) : (
          <div className="space-y-1">
            {filtered.map((t) => {
              const isDeactivated = t.status?.toLowerCase() === "no_bid";
              const isExpanded = expandedId === t.id;

              return (
                <div key={t.id} className={`rounded-[14px] overflow-hidden ${isDeactivated ? "bg-[var(--bf-redbg)]/30" : "bg-[var(--bf-soft)]"}`}>
                  {/* Row */}
                  <div
                    className="flex items-center gap-3 px-4 py-3 cursor-pointer hover:bg-white/40 transition-colors"
                    onClick={() => setExpandedId(isExpanded ? null : t.id)}
                  >
                    {/* Status */}
                    <div className="w-[110px] shrink-0">
                      {statusTag(t.status)}
                    </div>

                    {/* Title */}
                    <div className="flex-1 min-w-0">
                      <p className={`text-[13px] font-bold truncate ${isDeactivated ? "text-[var(--bf-ink3)] line-through decoration-1" : ""}`}>
                        {t.title}
                      </p>
                      <p className="text-[12px] text-[var(--bf-ink3)] font-medium mt-0.5">
                        {t.tender_code || "—"} · {t.procuring_entity || "—"}
                      </p>
                    </div>

                    {/* Value */}
                    <div className="text-right w-[80px] shrink-0">
                      <p className="text-[13px] font-bold">{fmt(t.estimated_value)}</p>
                    </div>

                    {/* Điều kiện dự thầu */}
                    <div className="text-right w-[50px] shrink-0">
                      {t.win_probability != null ? (
                        <span className={`text-[13px] font-bold ${
                          t.win_probability >= 0.6 ? "text-[var(--bf-gd)]"
                            : t.win_probability >= 0.3 ? "text-[var(--bf-amt)]"
                            : "text-[var(--bf-redt)]"
                        }`}>
                          {Math.round(t.win_probability * 100)}%
                        </span>
                      ) : (
                        <span className="text-[12px] text-[var(--bf-ink3)]">—</span>
                      )}
                    </div>

                    {/* Actions */}
                    <div className="flex items-center gap-1 shrink-0">
                      <Link
                        href={`/tenders/${t.id}`}
                        onClick={(e) => e.stopPropagation()}
                        className="p-2 rounded-full hover:bg-[var(--bf-g2)] text-[var(--bf-ink3)] hover:text-[var(--bf-g)] transition-colors"
                        title="Xem chi tiết"
                      >
                        <Eye className="size-4" />
                      </Link>
                      {isDeactivated && (
                        <button
                          onClick={(e) => { e.stopPropagation(); reactivateMutation.mutate(t.id); }}
                          disabled={reactivateMutation.isPending}
                          className="p-2 rounded-full hover:bg-[var(--bf-g2)] text-[var(--bf-ink3)] hover:text-[var(--bf-g)] transition-colors cursor-pointer"
                          title="Theo dõi lại"
                        >
                          <RotateCcw className="size-4" />
                        </button>
                      )}
                      {(isDeactivated || t.status?.toLowerCase() === "draft") && (
                        <button
                          onClick={(e) => { e.stopPropagation(); if (confirm(`Xóa gói thầu "${t.title.substring(0, 40)}"?`)) deleteMutation.mutate(t.id); }}
                          disabled={deleteMutation.isPending}
                          className="p-2 rounded-full hover:bg-[var(--bf-redbg)] text-[var(--bf-ink3)] hover:text-[var(--bf-redt)] transition-colors cursor-pointer"
                          title="Xóa"
                        >
                          <Trash2 className="size-4" />
                        </button>
                      )}
                      {isExpanded ? <ChevronUp className="size-4 text-[var(--bf-ink3)]" /> : <ChevronDown className="size-4 text-[var(--bf-ink3)]" />}
                    </div>
                  </div>

                  {/* Expanded detail */}
                  {isExpanded && (
                    <div className="px-4 pb-4 pt-1 border-t border-[var(--bf-line)]">
                      {isDeactivated && expandedDetail?.decision_reason ? (
                        <div className="flex items-start gap-2 bg-[var(--bf-redbg)] rounded-[10px] p-3">
                          <XCircle className="size-4 text-[var(--bf-redt)] shrink-0 mt-0.5" />
                          <div>
                            <p className="text-[12.5px] font-bold text-[var(--bf-redt)]">Lý do bỏ theo dõi</p>
                            <p className="text-[12.5px] font-medium text-[var(--bf-redt)] mt-1 opacity-80">
                              {expandedDetail.decision_reason}
                            </p>
                          </div>
                        </div>
                      ) : (
                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                          <div>
                            <p className="text-[11px] font-semibold text-[var(--bf-ink3)]">Giá trị</p>
                            <p className="text-[13px] font-bold mt-0.5">{fmt(t.estimated_value)}</p>
                          </div>
                          <div>
                            <p className="text-[11px] font-semibold text-[var(--bf-ink3)]">Hạn nộp</p>
                            <p className="text-[13px] font-medium mt-0.5">
                              {t.submission_deadline ? new Date(t.submission_deadline).toLocaleDateString("vi-VN") : "—"}
                            </p>
                          </div>
                          <div>
                            <p className="text-[11px] font-semibold text-[var(--bf-ink3)]">Điều kiện dự thầu</p>
                            <p className="text-[13px] font-bold mt-0.5">
                              {t.win_probability != null ? `${Math.round(t.win_probability * 100)}%` : "Chưa đánh giá"}
                            </p>
                          </div>
                          <div>
                            <p className="text-[11px] font-semibold text-[var(--bf-ink3)]">Tạo lúc</p>
                            <p className="text-[13px] font-medium mt-0.5">
                              {new Date(t.created_at).toLocaleDateString("vi-VN")}
                            </p>
                          </div>
                        </div>
                      )}

                      {isDeactivated && (
                        <button
                          onClick={() => reactivateMutation.mutate(t.id)}
                          disabled={reactivateMutation.isPending}
                          className="mt-3 inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-[12.5px] font-bold bg-[var(--bf-g)] text-white hover:opacity-90 transition-all cursor-pointer disabled:opacity-50"
                        >
                          <RotateCcw className="size-3.5" />
                          {reactivateMutation.isPending ? "Đang xử lý..." : "Theo dõi lại gói thầu này"}
                        </button>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
