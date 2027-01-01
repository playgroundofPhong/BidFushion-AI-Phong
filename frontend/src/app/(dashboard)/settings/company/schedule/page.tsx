"use client";

import { useQuery } from "@tanstack/react-query";
import apiClient from "@/lib/api-client";
import { Loader2, Activity, Zap, DollarSign, Clock } from "lucide-react";
import { Paginated } from "@/components/paginated";

interface CostSummary {
  total_analyzed: number;
  total_calls: number;
  total_tokens: number;
  total_cost_usd: number;
  avg_elapsed_s: number;
  avg_cost_per_tender: number;
}

interface CostByTender {
  id: string;
  tender_code: string;
  title: string;
  calls: number;
  tokens: number;
  cost_usd: number;
  elapsed_s: number;
  analyzed_at: string;
}

interface ActivitySummary {
  total: number;
  done: number;
  todo: number;
  in_progress: number;
  blocked: number;
  completion_rate: number;
}

function fmtTokens(val: number): string {
  if (val >= 1e6) return `${(val / 1e6).toFixed(1)}M`;
  if (val >= 1e3) return `${(val / 1e3).toFixed(1)}K`;
  return val.toLocaleString("vi-VN");
}

function fmtUsd(val: number): string {
  return `$${val.toFixed(2)}`;
}

function fmtDate(iso: string): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" });
}

function fmtTime(seconds: number): string {
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  return `${(seconds / 60).toFixed(1)}m`;
}

export default function SchedulePage() {
  const costSummaryQuery = useQuery<CostSummary>({
    queryKey: ["monitoring-cost-summary"],
    queryFn: async () => (await apiClient.get("/monitoring/cost-summary")).data,
  });

  const costByTenderQuery = useQuery<CostByTender[]>({
    queryKey: ["monitoring-cost-by-tender"],
    queryFn: async () => (await apiClient.get("/monitoring/cost-by-tender")).data,
  });

  const activityQuery = useQuery<ActivitySummary>({
    queryKey: ["monitoring-activity-summary"],
    queryFn: async () => (await apiClient.get("/monitoring/activity-summary")).data,
  });

  const cost = costSummaryQuery.data;
  const tenders = costByTenderQuery.data || [];
  const activity = activityQuery.data;
  const isLoading = costSummaryQuery.isLoading || costByTenderQuery.isLoading || activityQuery.isLoading;

  const completionRate = activity?.completion_rate ?? 0;

  return (
    <div className="flex flex-col gap-[14px]">
      <div>
        <h1>Giám sát hệ thống</h1>
        <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
          Theo dõi chi phí API, hiệu suất phân tích và tiến độ hoạt động.
        </p>
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="size-6 animate-spin text-[var(--bf-ink3)]" />
        </div>
      ) : (
        <>
          {/* 4 KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-[14px]">
            <div className="bg-[var(--bf-card)] rounded-[22px] p-[18px] transition-all duration-250 hover:bg-[var(--bf-inv)] hover:text-white group">
              <div className="flex items-center gap-2 mb-2">
                <div className="w-9 h-9 rounded-[12px] bg-[var(--bf-g2)] grid place-items-center flex-shrink-0">
                  <Activity className="size-5 text-[var(--bf-g)]" />
                </div>
                <span className="font-semibold text-[13px] opacity-75">Tổng phân tích</span>
              </div>
              <strong className="block text-[26px] font-semibold tracking-[-0.04em] leading-[1.15]">
                {cost?.total_analyzed ?? 0}
              </strong>
              <p className="text-[12px] text-[var(--bf-ink3)] font-medium mt-1 group-hover:text-white/60">
                {cost?.total_calls ?? 0} lượt gọi API
              </p>
            </div>

            <div className="bg-[var(--bf-card)] rounded-[22px] p-[18px] transition-all duration-250 hover:bg-[var(--bf-inv)] hover:text-white group">
              <div className="flex items-center gap-2 mb-2">
                <div className="w-9 h-9 rounded-[12px] bg-[var(--bf-vibg)] grid place-items-center flex-shrink-0">
                  <Zap className="size-5 text-[var(--bf-vit)]" />
                </div>
                <span className="font-semibold text-[13px] opacity-75">Tổng tokens</span>
              </div>
              <strong className="block text-[26px] font-semibold tracking-[-0.04em] leading-[1.15]">
                {fmtTokens(cost?.total_tokens ?? 0)}
              </strong>
              <p className="text-[12px] text-[var(--bf-ink3)] font-medium mt-1 group-hover:text-white/60">
                tokens đã sử dụng
              </p>
            </div>

            <div className="bg-[var(--bf-card)] rounded-[22px] p-[18px] transition-all duration-250 hover:bg-[var(--bf-inv)] hover:text-white group">
              <div className="flex items-center gap-2 mb-2">
                <div className="w-9 h-9 rounded-[12px] bg-[var(--bf-ambg)] grid place-items-center flex-shrink-0">
                  <DollarSign className="size-5 text-[var(--bf-amt)]" />
                </div>
                <span className="font-semibold text-[13px] opacity-75">Tổng chi phí</span>
              </div>
              <strong className="block text-[26px] font-semibold tracking-[-0.04em] leading-[1.15]">
                {fmtUsd(cost?.total_cost_usd ?? 0)}
              </strong>
              <p className="text-[12px] text-[var(--bf-ink3)] font-medium mt-1 group-hover:text-white/60">
                TB {fmtUsd(cost?.avg_cost_per_tender ?? 0)}/gói
              </p>
            </div>

            <div className="bg-[var(--bf-card)] rounded-[22px] p-[18px] transition-all duration-250 hover:bg-[var(--bf-inv)] hover:text-white group">
              <div className="flex items-center gap-2 mb-2">
                <div className="w-9 h-9 rounded-[12px] bg-[var(--bf-g2)] grid place-items-center flex-shrink-0">
                  <Clock className="size-5 text-[var(--bf-g)]" />
                </div>
                <span className="font-semibold text-[13px] opacity-75">Tốc độ TB</span>
              </div>
              <strong className="block text-[26px] font-semibold tracking-[-0.04em] leading-[1.15]">
                {fmtTime(cost?.avg_elapsed_s ?? 0)}
              </strong>
              <p className="text-[12px] text-[var(--bf-ink3)] font-medium mt-1 group-hover:text-white/60">
                trung bình mỗi gói thầu
              </p>
            </div>
          </div>

          {/* Activity Completion + Table Row */}
          <div className="grid grid-cols-1 lg:grid-cols-[320px_1fr] gap-[14px]">
            {/* Activity Ring */}
            <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
              <h2 className="text-[17px] font-bold tracking-[-0.015em] mb-[14px]">Tiến độ hoạt động</h2>
              <div className="flex items-center justify-center mb-4">
                <div className="relative w-[140px] h-[140px]">
                  <svg viewBox="0 0 140 140" className="w-full h-full -rotate-90">
                    <circle cx="70" cy="70" r="58" fill="none" stroke="var(--bf-line)" strokeWidth="12" />
                    <circle
                      cx="70" cy="70" r="58" fill="none"
                      stroke="var(--bf-g)"
                      strokeWidth="12"
                      strokeLinecap="round"
                      strokeDasharray={`${completionRate * 3.64} 364`}
                    />
                  </svg>
                  <div className="absolute inset-0 flex items-center justify-center">
                    <span className="text-[28px] font-bold tracking-[-0.03em]">{Math.round(completionRate)}%</span>
                  </div>
                </div>
              </div>
              <div className="space-y-[8px]">
                {[
                  { label: "Hoàn thành", value: activity?.done ?? 0, cls: "bg-[var(--bf-g)]" },
                  { label: "Đang xử lý", value: activity?.in_progress ?? 0, cls: "bg-[var(--bf-vit)]" },
                  { label: "Chưa làm", value: activity?.todo ?? 0, cls: "bg-[var(--bf-ink3)]" },
                  { label: "Bị chặn", value: activity?.blocked ?? 0, cls: "bg-[var(--bf-amt)]" },
                ].map((item) => (
                  <div key={item.label} className="flex items-center justify-between text-[13px]">
                    <div className="flex items-center gap-2">
                      <span className={`w-[10px] h-[10px] rounded-full ${item.cls}`} />
                      <span className="font-medium">{item.label}</span>
                    </div>
                    <span className="font-bold">{item.value}</span>
                  </div>
                ))}
                <div className="flex items-center justify-between text-[13px] pt-[6px] border-t border-[var(--bf-line)]">
                  <span className="font-semibold">Tổng</span>
                  <span className="font-bold">{activity?.total ?? 0}</span>
                </div>
              </div>
            </div>

            {/* Cost per Tender Table */}
            <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
              <h2 className="text-[17px] font-bold tracking-[-0.015em] mb-[14px]">Chi phí theo gói thầu</h2>
              {tenders.length === 0 ? (
                <div className="text-center py-[44px] px-5">
                  <p className="text-[var(--bf-ink3)] text-[13px] font-medium">Chưa có dữ liệu phân tích.</p>
                </div>
              ) : (
                <Paginated items={tenders}>
                  {(rows) => (
                    <div className="overflow-x-auto -mx-2">
                      <table className="w-full border-collapse">
                        <thead>
                          <tr>
                            <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Mã</th>
                            <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Tên gói</th>
                            <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Calls</th>
                            <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Tokens</th>
                            <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Chi phí</th>
                            <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Thời gian</th>
                            <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Ngày</th>
                          </tr>
                        </thead>
                        <tbody>
                          {rows.map((t) => (
                            <tr key={t.id} className="group">
                              <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-bold rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors whitespace-nowrap">
                                {t.tender_code || "—"}
                              </td>
                              <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium group-hover:bg-[var(--bf-soft)] transition-colors">
                                {t.title}
                              </td>
                              <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-semibold text-right group-hover:bg-[var(--bf-soft)] transition-colors">
                                {t.calls}
                              </td>
                              <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-semibold text-right group-hover:bg-[var(--bf-soft)] transition-colors whitespace-nowrap">
                                {fmtTokens(t.tokens)}
                              </td>
                              <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-bold text-right group-hover:bg-[var(--bf-soft)] transition-colors whitespace-nowrap">
                                <span className="text-[var(--bf-amt)]">{fmtUsd(t.cost_usd)}</span>
                              </td>
                              <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-right text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors whitespace-nowrap">
                                {fmtTime(t.elapsed_s)}
                              </td>
                              <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors whitespace-nowrap">
                                {fmtDate(t.analyzed_at)}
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
        </>
      )}
    </div>
  );
}
