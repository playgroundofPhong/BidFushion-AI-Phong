"use client";

import { useQuery, useQueries } from "@tanstack/react-query";
import { useAuth } from "@/hooks/use-auth";
import apiClient from "@/lib/api-client";
import { Sparkles } from "lucide-react";
import Link from "next/link";
import { HoursCard } from "@/components/charts";
import { SHOW_BID_PLANNING, SHOW_BID_RESULTS } from "@/lib/features";
import { ResultsSection } from "@/components/results-section";
import {
  AnalyzedCard, DueSoonCard, LowMatchCard,
  DUE_SOON_DAYS, LOW_MATCH_PERCENT, type LoadState,
} from "@/components/overview-cards";

interface TenderItem {
  id: string;
  title: string;
  status: string;
  submission_deadline: string | null;
}

interface AnalysisBrief {
  win_probability: number | null;
  analysis: {
    status?: string;
    error?: string;
    errors?: string[];
      } | null;
}

const DAY_MS = 86_400_000;

/** Số ngày còn lại (làm tròn lên); null nếu không có hạn hoặc đã quá hạn. */
function daysLeft(iso: string | null): number | null {
  if (!iso) return null;
  const left = new Date(iso).getTime() - Date.now();
  return left >= 0 ? Math.ceil(left / DAY_MS) : null;
}

function loadState(queries: { isPending: boolean; isError: boolean }[]): LoadState {
  if (queries.some((q) => q.isError)) return "error";
  return queries.some((q) => q.isPending) ? "loading" : "ready";
}

export default function DashboardPage() {
  const { user } = useAuth();

  const tendersQuery = useQuery<TenderItem[]>({
    queryKey: ["tenders", { pageSize: 100 }],
    queryFn: async () => (await apiClient.get("/tenders", { params: { page_size: 100 } })).data,
    // Luôn lấy lại khi mở Tổng quan; còn gói đang phân tích thì hỏi lại mỗi 5 giây.
    refetchOnMount: "always",
    refetchInterval: (query) =>
      query.state.data?.some((t) => t.status?.toLowerCase() === "analyzing") ? 5000 : false,
  });
  const tenders = tendersQuery.data ?? [];

  const analysisQueries = useQueries({
    queries: tenders.map((t) => ({
      queryKey: ["tender-analysis-brief", t.id, t.status],
      refetchOnMount: "always" as const,
      queryFn: async (): Promise<AnalysisBrief> => (await apiClient.get(`/tenders/${t.id}/analysis`)).data,
    })),
  });

  const listState = loadState([tendersQuery]);
  const analysisState = listState === "ready" ? loadState(analysisQueries) : listState;
  const dueSoon = tenders
    .flatMap((t) => {
      const left = daysLeft(t.submission_deadline);
      return left != null && left <= DUE_SOON_DAYS ? [{ id: t.id, title: t.title, daysLeft: left }] : [];
    })
    .sort((a, b) => a.daysLeft - b.daysLeft);

  const analyses = analysisQueries.map((q) => q.data?.analysis);
  // Cùng con số "Điều kiện dự thầu" với trang chi tiết và danh sách gói thầu.
  const scored = tenders.flatMap((t, i) => {
    const score = analysisQueries[i]?.data?.win_probability;
    return score == null ? [] : [{ id: t.id, title: t.title, percent: Math.round(score * 100) }];
  });
  const lowMatch = scored.filter((t) => t.percent < LOW_MATCH_PERCENT).sort((a, b) => a.percent - b.percent);

  // Một gói tính là đã phân tích khi có kết quả và lần chạy gần nhất không lỗi.
  const notAnalyzed = tenders.flatMap((t, i) => {
    const analysis = analyses[i];
    const running = t.status?.toLowerCase() === "analyzing";
    const failed = !running && analysis?.status === "error";
    if (!running && analysis && !failed) return [];
    const detail = analysis?.errors?.join("; ") || analysis?.error;
    const reason = running ? "Đang phân tích" : failed ? `Lỗi: ${detail || "không rõ nguyên nhân"}` : "Chưa chạy phân tích";
    return [{ id: t.id, title: t.title, reason, failed }];
  });

  const steps = [
    { title: "Khai hồ sơ năng lực", desc: "Nhập hợp đồng, nhân sự, tài chính, chứng chỉ của doanh nghiệp.", href: "/company" },
    { title: "Tải lên hồ sơ mời thầu", desc: "Tải lên file HSMT của gói thầu muốn tham gia.", href: null },
    { title: "AI phân tích yêu cầu", desc: "AI đọc hồ sơ và trích ra các yêu cầu dự thầu.", href: null },
    { title: "Đối chiếu năng lực", desc: "So từng yêu cầu với hồ sơ năng lực để biết đạt hay thiếu.", href: null },
    { title: "Xử lý việc cần làm", desc: "Bổ sung phần còn thiếu theo danh sách việc của từng gói.", href: null },
  ];

  const firstName = user?.full_name?.split(" ").pop() || "bạn";

  return (
    <div className="flex flex-col gap-[14px]">
      {/* Header */}
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div className="flex-1 min-w-[300px]">
          <h1 className="text-[28px] font-semibold tracking-[-0.03em] leading-[1.25]">
            Chào {firstName}
          </h1>
          <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-[9px] max-w-[86ch]">
            Trang này tổng hợp tình hình các gói thầu.
          </p>
        </div>
        <Link
          href="/tenders"
          className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-card)] text-[var(--bf-ink)] shadow-[inset_0_0_0_1.3px_var(--bf-n2)] hover:bg-[var(--bf-inv)] hover:text-white hover:shadow-none transition-all duration-200"
        >
          <Sparkles className="size-[16px]" />
          Chạy thử luồng đầy
        </Link>
      </div>

      {/* Các bước sử dụng */}
      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <h2 className="text-[17px] font-bold tracking-[-0.015em] mb-[14px]">Các bước sử dụng</h2>
        <ol className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-[10px]">
          {steps.map((step, i) => {
            const body = (
              <>
                <span className="size-[28px] rounded-full grid place-items-center bg-[var(--bf-g)] text-white font-bold text-[13px]">{i + 1}</span>
                <strong className="text-[13.5px] font-bold mt-[10px]">{step.title}</strong>
                <span className="text-[12.5px] font-medium text-[var(--bf-ink2)] mt-1">{step.desc}</span>
              </>
            );
            const cls = "flex flex-col h-full rounded-[16px] bg-[var(--bf-soft)] p-[14px]";
            return (
              <li key={step.title}>
                {step.href
                  ? <Link href={step.href} className={`${cls} hover:bg-[var(--bf-g2)] transition-colors`}>{body}</Link>
                  : <div className={cls}>{body}</div>}
              </li>
            );
          })}
        </ol>
      </div>

      {/* Chỉ số */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-[14px]">
        <DueSoonCard state={listState} tenders={dueSoon} />
        <LowMatchCard
          state={analysisState}
          tenders={lowMatch}
        />
        <AnalyzedCard
          state={analysisState}
          analyzed={tenders.length - notAnalyzed.length}
          total={tenders.length}
          notAnalyzed={notAnalyzed}
        />
        {SHOW_BID_PLANNING && <HoursCard used={320} quota={800} />}
      </div>

      {SHOW_BID_RESULTS && <ResultsSection />}
    </div>
  );
}
