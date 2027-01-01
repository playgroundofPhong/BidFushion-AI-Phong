"use client";

import { useState } from "react";
import { Search, Trophy, TrendingDown, MoreVertical, Pencil, Trash2 } from "lucide-react";
import { PriceGapCard, WinRateCard } from "@/components/charts";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { SHOW_BID_PLANNING } from "@/lib/features";
import { Paginated } from "@/components/paginated";

type Result = {
  id: string;
  name: string;
  entity: string;
  result: "won" | "lost";
  bidPrice: number;
  winPrice: number;
  hours: number;
  actualHours: number;
  reason: string;
  date: string;
};

const INITIAL_DATA: Result[] = [
  { id: "KQ1", name: "Mạng nội bộ Trường Đại học K", entity: "Trường Đại học K", result: "won", bidPrice: 9.8, winPrice: 9.8, hours: 190, actualHours: 205, reason: "Giải pháp kỹ thuật đạt điểm cao nhất.", date: "08/12/2026" },
  { id: "KQ2", name: "Phần mềm lưu trữ hồ sơ", entity: "Sở Nội vụ tỉnh T", result: "lost", bidPrice: 11.4, winPrice: 10.2, hours: 230, actualHours: 260, reason: "Giá dự thầu cao hơn giá trúng thầu.", date: "26/11/2026" },
  { id: "KQ3", name: "Hạ tầng mạng Bệnh viện V", entity: "Bệnh viện V", result: "won", bidPrice: 13.1, winPrice: 13.1, hours: 260, actualHours: 240, reason: "Có hợp đồng tương tự trong ngành y tế.", date: "30/10/2026" },
  { id: "KQ4", name: "Giám sát an toàn thông tin", entity: "Ngân hàng P", result: "lost", bidPrice: 16.5, winPrice: 15.9, hours: 210, actualHours: 215, reason: "Hồ sơ thiếu chứng chỉ ISO 27001.", date: "12/10/2026" },
];

function resultTag(result: "won" | "lost") {
  if (result === "won") {
    return (
      <span className="inline-flex items-center gap-1 text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap bg-[var(--bf-g2)] text-[var(--bf-gd)]">
        <Trophy className="size-3" /> Trúng thầu
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 text-[12.5px] font-bold rounded-full px-[11px] py-[3px] whitespace-nowrap bg-[var(--bf-redbg)] text-[var(--bf-redt)]">
      <TrendingDown className="size-3" /> Trượt thầu
    </span>
  );
}

const INPUT_CLS =
  "w-full min-h-[40px] rounded-[12px] bg-[var(--bf-soft)] border-[1.5px] border-transparent px-3 py-2 font-medium outline-none focus:border-[var(--bf-ink)]";

function EditResultForm({ item, onSave, onCancel }: {
  item: Result;
  onSave: (next: Result) => void;
  onCancel: () => void;
}) {
  const [result, setResult] = useState(item.result);
  const [bidPrice, setBidPrice] = useState(String(item.bidPrice));
  const [winPrice, setWinPrice] = useState(String(item.winPrice));
  const [reason, setReason] = useState(item.reason);

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        onSave({ ...item, result, bidPrice: Number(bidPrice), winPrice: Number(winPrice), reason: reason.trim() });
      }}
    >
      <label className="flex flex-col gap-1 font-semibold text-[13px]">
        Kết quả
        <select className={INPUT_CLS} value={result} onChange={(e) => setResult(e.target.value as Result["result"])}>
          <option value="won">Trúng thầu</option>
          <option value="lost">Trượt thầu</option>
        </select>
      </label>
      {SHOW_BID_PLANNING && (
        <div className="grid grid-cols-2 gap-3">
          <label className="flex flex-col gap-1 font-semibold text-[13px]">
            Giá dự thầu (tỷ)
            <input type="number" step="any" min="0" required className={INPUT_CLS} value={bidPrice} onChange={(e) => setBidPrice(e.target.value)} />
          </label>
          <label className="flex flex-col gap-1 font-semibold text-[13px]">
            Giá trúng (tỷ)
            <input type="number" step="any" min="0" required className={INPUT_CLS} value={winPrice} onChange={(e) => setWinPrice(e.target.value)} />
          </label>
        </div>
      )}
      <label className="flex flex-col gap-1 font-semibold text-[13px]">
        Lý do
        <textarea rows={3} className={INPUT_CLS} value={reason} onChange={(e) => setReason(e.target.value)} />
      </label>
      <div className="flex justify-end gap-2">
        <button type="button" onClick={onCancel} className="min-h-[40px] px-4 rounded-full font-bold text-[13px] shadow-[inset_0_0_0_1.3px_var(--bf-n2)] cursor-pointer">
          Huỷ
        </button>
        <button type="submit" className="min-h-[40px] px-4 rounded-full font-bold text-[13px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] cursor-pointer">
          Lưu
        </button>
      </div>
    </form>
  );
}

export function ResultsSection() {
  const [data, setData] = useState(INITIAL_DATA);
  const [editing, setEditing] = useState<Result | null>(null);
  const [search, setSearch] = useState("");
  const filtered = data.filter(
    (d) =>
      !search ||
      d.name.toLowerCase().includes(search.toLowerCase()) ||
      d.entity.toLowerCase().includes(search.toLowerCase())
  );

  const wonCount = data.filter((d) => d.result === "won").length;

  return (
    <div className="flex flex-col gap-[14px]">
      <div className={`grid grid-cols-1 gap-[14px] ${SHOW_BID_PLANNING ? "lg:grid-cols-2" : ""}`}>
        <WinRateCard won={wonCount} lost={data.length - wonCount} />
        {SHOW_BID_PLANNING && <PriceGapCard lost={data.filter((d) => d.result === "lost")} />}
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <header className="flex items-center gap-2 mb-[14px] flex-wrap">
          <h2 className="text-[17px] font-bold tracking-[-0.015em]">Kết quả đấu thầu</h2>
          <div className="flex-1" />
          <div className="max-w-[320px] flex items-center gap-2 bg-[var(--bf-soft)] rounded-full px-[14px] h-[42px] flex-1">
            <Search className="size-[18px] text-[var(--bf-ink3)] flex-shrink-0" />
            <input
              className="border-0 bg-transparent outline-none w-full font-medium text-[13px]"
              placeholder="Tìm kiếm..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
        </header>

        <Paginated items={filtered} resetKey={search}>
          {(rows) => (
            <div className="overflow-x-auto -mx-2">
              <table className="w-full border-collapse">
                <thead>
                  <tr>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Tên gói thầu</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Chủ đầu tư</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Kết quả</th>
                    {SHOW_BID_PLANNING && <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Giá dự thầu (tỷ)</th>}
                    {SHOW_BID_PLANNING && <th className="text-right text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Giá trúng (tỷ)</th>}
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Lý do</th>
                    <th className="text-left text-[12.5px] font-semibold text-[var(--bf-ink3)] px-3 pb-[10px] whitespace-nowrap">Ngày</th>
                <th className="px-3 pb-[10px]"><span className="sr-only">Thao tác</span></th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.id} className="group">
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] font-bold text-[13px] rounded-l-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {r.name}
                      </td>
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {r.entity}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {resultTag(r.result)}
                      </td>
                      {SHOW_BID_PLANNING && (
                        <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-right font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                          {r.bidPrice}
                        </td>
                      )}
                      {SHOW_BID_PLANNING && (
                        <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-right font-bold text-[13px] group-hover:bg-[var(--bf-soft)] transition-colors">
                          {r.winPrice}
                        </td>
                      )}
                      <td className="cell-text px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium text-[var(--bf-ink2)] group-hover:bg-[var(--bf-soft)] transition-colors">
                        {r.reason}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-[13px] font-medium group-hover:bg-[var(--bf-soft)] transition-colors whitespace-nowrap">
                        {r.date}
                      </td>
                      <td className="px-3 py-[13px] border-t border-[var(--bf-line)] text-right rounded-r-[12px] group-hover:bg-[var(--bf-soft)] transition-colors">
                        <DropdownMenu>
                          <DropdownMenuTrigger aria-label={`Thao tác với ${r.name}`} className="size-[30px] rounded-full grid place-items-center ml-auto hover:bg-[var(--bf-n1)] cursor-pointer">
                            <MoreVertical className="size-[16px]" />
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end" className="w-44">
                            <DropdownMenuItem onClick={() => setEditing(r)}>
                              <Pencil /> Cập nhật kết quả
                            </DropdownMenuItem>
                            <DropdownMenuItem
                              variant="destructive"
                              onClick={() => {
                                if (confirm(`Xoá kết quả của gói "${r.name}"?`)) setData((prev) => prev.filter((d) => d.id !== r.id));
                              }}
                            >
                              <Trash2 /> Xoá
                            </DropdownMenuItem>
                          </DropdownMenuContent>
                        </DropdownMenu>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Paginated>
      </div>

      <Dialog open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <DialogContent>
          <DialogTitle>{editing?.name}</DialogTitle>
          {editing && (
            <EditResultForm
              key={editing.id}
              item={editing}
              onCancel={() => setEditing(null)}
              onSave={(next) => {
                setData((prev) => prev.map((d) => (d.id === next.id ? next : d)));
                setEditing(null);
              }}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
