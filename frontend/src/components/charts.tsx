const CARD_CLS = "bg-[var(--bf-card)] rounded-[22px] p-[18px]";
const TITLE_CLS = "font-semibold text-[13px] text-[var(--bf-ink2)]";

function Legend({ items }: { items: { label: string; color: string }[] }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[12.5px] font-medium text-[var(--bf-ink2)]">
      {items.map((item) => (
        <li key={item.label} className="flex items-center gap-[6px]">
          <span className="size-[10px] rounded-full" style={{ backgroundColor: item.color }} />
          {item.label}
        </li>
      ))}
    </ul>
  );
}

/** Vòng tròn nhiều phần. `total` lớn hơn tổng các phần thì phần dư là nền xám. */
export function Ring({ segments, total, center, label }: {
  segments: { label: string; value: number; color: string }[];
  total: number;
  center: string;
  label: string;
}) {
  const radius = 48;
  const length = 2 * Math.PI * radius;
  const gap = segments.filter((s) => s.value > 0 && s.value < total).length > 0 ? 2 : 0;

  return (
    <svg viewBox="0 0 120 120" className="size-[120px] shrink-0" role="img" aria-label={label}>
      <circle cx="60" cy="60" r={radius} fill="none" stroke="var(--bf-n1)" strokeWidth="12" />
      {segments.map((s, i) => {
        const before = segments.slice(0, i).reduce((sum, prev) => sum + prev.value, 0);
        const size = total > 0 ? (s.value / total) * length : 0;
        return size > 0 ? (
          <circle
            key={s.label}
            cx="60" cy="60" r={radius} fill="none" stroke={s.color} strokeWidth="12"
            strokeDasharray={`${Math.max(size - gap, 0)} ${length}`}
            strokeDashoffset={-(total > 0 ? (before / total) * length : 0)}
            transform="rotate(-90 60 60)"
          >
            <title>{`${s.label}: ${s.value}`}</title>
          </circle>
        ) : null;
      })}
      <text x="60" y="60" textAnchor="middle" dominantBaseline="central" className="fill-[var(--bf-ink)] text-[22px] font-semibold">
        {center}
      </text>
    </svg>
  );
}

export function HoursCard({ used, quota }: { used: number; quota: number }) {
  return (
    <div className={`${CARD_CLS} flex items-center gap-4`}>
      <div className="flex-1 min-w-0">
        <span className={TITLE_CLS}>Giờ công đang làm hồ sơ thầu</span>
        <strong className="block text-[30px] font-semibold tracking-[-0.04em] mt-1 leading-none">
          {used} <small className="text-[15px] font-semibold tracking-normal">giờ</small>
        </strong>
        <p className="text-[12.5px] text-[var(--bf-ink3)] font-medium mt-2">
          Còn {quota - used} giờ trong quỹ {quota} giờ của quý
        </p>
      </div>
      <Ring
        segments={[{ label: "Giờ đã dùng", value: used, color: "var(--bf-g)" }]}
        total={quota}
        center={`${Math.round((used / quota) * 100)}%`}
        label={`Đã dùng ${used} trên ${quota} giờ`}
      />
    </div>
  );
}

export function WinRateCard({ won, lost }: { won: number; lost: number }) {
  const total = won + lost;
  const rate = total > 0 ? Math.round((won / total) * 100) : 0;
  const segments = [
    { label: "Trúng thầu", value: won, color: "var(--bf-g)" },
    { label: "Trượt thầu", value: lost, color: "var(--bf-red)" },
  ];

  return (
    <div className={`${CARD_CLS} flex flex-col gap-3`}>
      <span className={TITLE_CLS}>Tỷ lệ trúng thầu · {total} gói đã có kết quả</span>
      <div className="flex-1 flex flex-col items-center justify-center gap-3">
        <Ring segments={segments} total={total} center={`${rate}%`} label={`Trúng ${won}, trượt ${lost}`} />
        <Legend items={segments.map((s) => ({ label: `${s.label}: ${s.value}`, color: s.color }))} />
      </div>
    </div>
  );
}

function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

const percent = (value: number) => `${value > 0 ? "+" : ""}${value.toLocaleString("vi-VN", { maximumFractionDigits: 1 })}%`;

/** Chỉ tính các gói trượt: gói trúng có giá trúng gần như bằng giá dự thầu nên sẽ kéo trung vị về 0. */
export function PriceGapCard({ lost }: { lost: { bidPrice: number; winPrice: number }[] }) {
  const gaps = lost.filter((r) => r.winPrice > 0).map((r) => ((r.bidPrice - r.winPrice) / r.winPrice) * 100);
  const higher = gaps.filter((g) => g > 0).length;

  return (
    <div className={`${CARD_CLS} flex flex-col gap-3`}>
      <span className={TITLE_CLS}>Chênh lệch giá ở các gói trượt</span>
      {gaps.length === 0 ? (
        <p className="text-[13px] font-medium text-[var(--bf-ink3)]">Chưa có gói trượt nào có giá trúng.</p>
      ) : (
        <div className="flex-1 flex flex-col justify-center gap-2">
          <strong className="text-[42px] font-semibold tracking-[-0.04em] leading-none">{percent(median(gaps))}</strong>
          <p className="text-[13px] font-medium text-[var(--bf-ink2)]">
            Trung vị mức giá của mình so với giá trúng thầu
          </p>
          <p className="text-[12.5px] font-medium text-[var(--bf-ink3)]">
            Dao động từ {percent(Math.min(...gaps))} đến {percent(Math.max(...gaps))}.
            Giá mình cao hơn ở {higher}/{gaps.length} gói trượt.
          </p>
        </div>
      )}
    </div>
  );
}
