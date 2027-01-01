"use client";

import { useState } from "react";
import Link from "next/link";
import { Ring } from "@/components/charts";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";

export const DUE_SOON_DAYS = 7;
export const URGENT_DAYS = 3;
export const LOW_MATCH_PERCENT = 70;

const CARD_CLS = "bg-[var(--bf-card)] rounded-[22px] p-5 flex flex-col gap-3";
const TITLE_CLS = "text-[15px] font-bold tracking-[-0.01em]";
const MUTED_CLS = "text-[12.5px] font-medium text-[var(--bf-ink3)]";

/** "loading" và "error" để không vẽ nhầm số 0 khi chưa có dữ liệu. */
export type LoadState = "loading" | "error" | "ready";

function Pending({ state }: { state: LoadState }) {
  return <p className={MUTED_CLS}>{state === "error" ? "Không tải được dữ liệu." : "Đang tải…"}</p>;
}

function BarRow({ label, value, max, color, text, href }: {
  label: string; value: number; max: number; color: string; text: string; href?: string;
}) {
  const body = (
    <>
      <div className="flex justify-between gap-3 text-[12.5px]">
        <span className="font-bold truncate">{label}</span>
        <span className="font-medium text-[var(--bf-ink2)] whitespace-nowrap">{text}</span>
      </div>
      <div className="h-[8px] rounded-full bg-[var(--bf-n1)] overflow-hidden mt-1">
        <div className="h-full rounded-full" style={{ width: `${max > 0 ? (value / max) * 100 : 0}%`, backgroundColor: color }} />
      </div>
    </>
  );
  return href ? <Link href={href} className="block hover:opacity-70">{body}</Link> : <div>{body}</div>;
}

export function DueSoonCard({ state, tenders }: {
  state: LoadState;
  tenders: { id: string; title: string; daysLeft: number }[];
}) {
  const urgent = tenders.filter((t) => t.daysLeft <= URGENT_DAYS).length;

  return (
    <div className={CARD_CLS}>
      <h2 className={TITLE_CLS}>Gói sắp tới hạn ({DUE_SOON_DAYS} ngày)</h2>
      {state !== "ready" ? <Pending state={state} /> : (
        <>
          <strong className="text-[34px] font-semibold tracking-[-0.04em] leading-none">
            {tenders.length} <small className="text-[15px] font-semibold tracking-normal">gói</small>
          </strong>
          <BarRow label={`Còn tối đa ${URGENT_DAYS} ngày`} value={urgent} max={tenders.length} color="var(--bf-red)" text={`${urgent} gói`} />
          <BarRow label={`Còn ${URGENT_DAYS + 1}–${DUE_SOON_DAYS} ngày`} value={tenders.length - urgent} max={tenders.length} color="#eb6834" text={`${tenders.length - urgent} gói`} />
          {tenders.length > 0 && (
            <ul className="border-t border-[var(--bf-line)] pt-3 flex flex-col gap-2">
              {tenders.slice(0, 3).map((t) => (
                <li key={t.id}>
                  <Link href={`/tenders/${t.id}`} className="flex justify-between gap-3 text-[12.5px] hover:underline">
                    <span className="font-bold truncate">{t.title}</span>
                    <span className={`font-bold whitespace-nowrap ${t.daysLeft <= URGENT_DAYS ? "text-[var(--bf-redt)]" : "text-[var(--bf-amt)]"}`}>
                      còn {t.daysLeft} ngày
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

export function LowMatchCard({ state, tenders }: {
  state: LoadState;
  tenders: { id: string; title: string; percent: number }[];
}) {
  const [showAll, setShowAll] = useState(false);
  const row = (t: (typeof tenders)[number]) => (
    <BarRow key={t.id} href={`/tenders/${t.id}`} label={t.title} value={t.percent} max={100} color="var(--bf-red)"
      text={`${t.percent}%`} />
  );

  return (
    <div className={CARD_CLS}>
      <h2 className={TITLE_CLS}>Điều kiện dự thầu dưới {LOW_MATCH_PERCENT}%</h2>
      {state !== "ready" ? <Pending state={state} /> : (
        <>
          <strong className="text-[34px] font-semibold tracking-[-0.04em] leading-none">
            {tenders.length} <small className="text-[15px] font-semibold tracking-normal">gói</small>
          </strong>
          {tenders.slice(0, 3).map(row)}
          {tenders.length > 3 && (
            <button type="button" onClick={() => setShowAll(true)} className="self-start text-[12.5px] font-bold text-[var(--bf-gd)] hover:underline cursor-pointer">
              Xem cả {tenders.length} gói cần cải thiện
            </button>
          )}
          <Dialog open={showAll} onOpenChange={setShowAll}>
            <DialogContent className="sm:max-w-lg">
              <DialogTitle>Gói cần cải thiện điều kiện dự thầu</DialogTitle>
              <div className="flex flex-col gap-3 max-h-[60vh] overflow-y-auto">{tenders.map(row)}</div>
            </DialogContent>
          </Dialog>
        </>
      )}
    </div>
  );
}

export function AnalyzedCard({ state, analyzed, total, notAnalyzed }: {
  state: LoadState;
  analyzed: number;
  total: number;
  notAnalyzed: { id: string; title: string; reason: string; failed: boolean }[];
}) {
  return (
    <div className={CARD_CLS}>
      <h2 className={TITLE_CLS}>Tỷ lệ hồ sơ được phân tích</h2>
      {state !== "ready" ? <Pending state={state} /> : (
        <>
          <div className="flex items-center gap-5">
            <Ring
              segments={[{ label: "Đã phân tích", value: analyzed, color: "var(--bf-g)" }]}
              total={total}
              center={total > 0 ? `${Math.round((analyzed / total) * 100)}%` : "—"}
              label={`Đã phân tích ${analyzed} trên ${total} gói`}
            />
            <p className="text-[13px] font-medium">
              <strong>{analyzed}/{total}</strong> gói đã được AI phân tích
            </p>
          </div>
          {notAnalyzed.length > 0 && (
            <div className="border-t border-[var(--bf-line)] pt-3">
              <p className={`${MUTED_CLS} mb-2`}>{notAnalyzed.length} gói chưa được phân tích</p>
              <ul className="flex flex-col gap-2 max-h-[180px] overflow-y-auto">
                {notAnalyzed.map((t) => (
                  <li key={t.id}>
                    <Link href={`/tenders/${t.id}`} className="block text-[12.5px] hover:underline">
                      <span className="block font-bold truncate">{t.title}</span>
                      <span title={t.reason} className={`block font-medium truncate ${t.failed ? "text-[var(--bf-redt)]" : "text-[var(--bf-ink3)]"}`}>
                        {t.reason}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
    </div>
  );
}
