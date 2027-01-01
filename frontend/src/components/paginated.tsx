"use client";

import { useState, type ReactNode } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";

const PAGE_SIZE = 10;

const BUTTON_CLS =
  "w-[34px] h-[34px] rounded-full grid place-items-center shadow-[inset_0_0_0_1.3px_var(--bf-n2)] hover:bg-[var(--bf-inv)] hover:text-white hover:shadow-none transition-all cursor-pointer disabled:opacity-40 disabled:pointer-events-none";

/** Chia trang phía client cho một bảng. Đổi `resetKey` (từ khoá, bộ lọc, tab) sẽ quay về trang 1. */
export function Paginated<T>({ items, resetKey = "", children }: {
  items: readonly T[];
  resetKey?: string;
  children: (rows: T[]) => ReactNode;
}) {
  const [state, setState] = useState({ page: 1, resetKey });
  const totalPages = Math.max(1, Math.ceil(items.length / PAGE_SIZE));
  const page = state.resetKey === resetKey ? Math.min(state.page, totalPages) : 1;
  if (state.resetKey !== resetKey) setState({ page: 1, resetKey });

  const start = (page - 1) * PAGE_SIZE;
  const rows = items.slice(start, start + PAGE_SIZE);
  const goTo = (next: number) => setState({ page: next, resetKey });

  return (
    <>
      {children(rows)}
      <div className="flex items-center justify-between gap-3 flex-wrap pt-[14px] text-[12.5px] font-medium text-[var(--bf-ink3)]">
        <span>
          Hiển thị {items.length === 0 ? 0 : `${start + 1}–${start + rows.length}`} trên tổng số {items.length} bản ghi
        </span>
        <div className="flex items-center gap-2">
          <button type="button" aria-label="Trang trước" className={BUTTON_CLS} disabled={page === 1} onClick={() => goTo(page - 1)}>
            <ChevronLeft className="size-[16px]" />
          </button>
          <span>Trang {page}/{totalPages}</span>
          <button type="button" aria-label="Trang sau" className={BUTTON_CLS} disabled={page === totalPages} onClick={() => goTo(page + 1)}>
            <ChevronRight className="size-[16px]" />
          </button>
        </div>
      </div>
    </>
  );
}
