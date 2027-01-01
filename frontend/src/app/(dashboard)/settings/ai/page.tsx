"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import apiClient from "@/lib/api-client";
import { Loader2, Sparkles, Save, X, Plus, Trash2, Zap, Server, ArrowRightLeft } from "lucide-react";

interface AITask {
  id: string;
  name: string;
  model_name: string | null;
  reasoning_mode: string | null;
  instructions: string | null;
  requires_approval: boolean | null;
  is_active: boolean | null;
}

interface StepConfig {
  label: string;
  provider: string;
  supports: string[];
}

interface LLMProviderInfo {
  default_provider: string;
  gemini_configured: boolean;
  smartbot_configured: boolean;
  smartbot_context_limit: string;
  gemini_context_limit: string;
  steps: Record<string, StepConfig>;
}

const MODEL_OPTIONS = ["V Flash", "V Swift", "V Pro"];
const REASONING_OPTIONS = ["Không suy luận", "Có suy luận", "Suy luận mức thấp", "Suy luận mức trung bình", "Suy luận mức cao nhất"];

function Toggle({ value, onChange }: { value: boolean; onChange: (v: boolean) => void }) {
  return (
    <button
      type="button"
      onClick={() => onChange(!value)}
      className={`w-[46px] h-[27px] rounded-full relative transition-colors flex-shrink-0 ${value ? "bg-[var(--bf-inv)]" : "bg-[var(--bf-n2)]"}`}
    >
      <span
        className="absolute w-[21px] h-[21px] rounded-full top-[3px] transition-all"
        style={{ left: value ? 22 : 3, background: value ? "var(--bf-g)" : "#fff" }}
      />
    </button>
  );
}

function EditModal({ task, onClose, onSaved }: { task: AITask | null; onClose: () => void; onSaved: () => void }) {
  const isNew = !task;
  const [form, setForm] = useState({
    name: task?.name || "",
    model_name: task?.model_name || "V Flash",
    reasoning_mode: task?.reasoning_mode || "Không suy luận",
    instructions: task?.instructions || "",
    requires_approval: task?.requires_approval ?? true,
    is_active: task?.is_active ?? true,
  });

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (isNew) {
        await apiClient.post("/ai-tasks", form);
      } else {
        await apiClient.put(`/ai-tasks/${task!.id}`, form);
      }
    },
    onSuccess: () => { onSaved(); onClose(); },
  });

  const inputCls = "w-full min-h-[44px] rounded-[var(--bf-r2)] bg-[var(--bf-soft)] border-[1.5px] border-transparent px-[14px] py-[10px] font-medium outline-none transition-all hover:border-[var(--bf-n2)] focus:border-[var(--bf-ink)] focus:bg-[var(--bf-card)]";

  return (
    <div className="fixed inset-0 z-50 grid place-items-center p-5" style={{ background: "rgba(0,0,0,0.42)" }} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="bg-[var(--bf-card)] rounded-[26px] p-[26px] w-full max-w-[540px] max-h-[90vh] overflow-y-auto" style={{ animation: "pop .34s cubic-bezier(.3,.9,.3,1)" }}>
        <style>{`@keyframes pop{from{transform:scale(.9) translateY(16px);opacity:0}}`}</style>

        <div className="flex items-center gap-3 mb-5">
          <div className="w-[38px] h-[38px] rounded-full bg-[var(--bf-g2)] grid place-items-center">
            <Sparkles className="size-[18px] text-[var(--bf-g)]" />
          </div>
          <div className="flex-1">
            <h2 className="text-[17px] font-bold tracking-[-0.015em]">{isNew ? "Thêm nhiệm vụ AI" : "Chỉnh sửa nhiệm vụ AI"}</h2>
          </div>
          <button onClick={onClose} className="w-[34px] h-[34px] rounded-full grid place-items-center hover:bg-[var(--bf-inv)] hover:text-white transition-colors">
            <X className="size-[18px]" />
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-[16px]">
          <div className="sm:col-span-2">
            <label className="font-semibold text-[13px] mb-[7px] block">Tên nhiệm vụ <span className="text-[var(--bf-red)]">*</span></label>
            <input className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="VD: Đọc hồ sơ mời thầu" />
          </div>

          <div>
            <label className="font-semibold text-[13px] mb-[7px] block">Mô hình</label>
            <select className={inputCls} value={form.model_name} onChange={(e) => setForm({ ...form, model_name: e.target.value })}>
              {MODEL_OPTIONS.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
            <p className="text-[11px] text-[var(--bf-ink3)] mt-1">Flash: nhanh, rẻ. Swift: cân bằng. Pro: cao nhất.</p>
          </div>

          <div>
            <label className="font-semibold text-[13px] mb-[7px] block">Cách suy luận</label>
            <select className={inputCls} value={form.reasoning_mode} onChange={(e) => setForm({ ...form, reasoning_mode: e.target.value })}>
              {REASONING_OPTIONS.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
          </div>

          <div className="sm:col-span-2">
            <label className="font-semibold text-[13px] mb-[7px] block">Hướng dẫn cho AI (Prompt) <span className="text-[var(--bf-red)]">*</span></label>
            <textarea
              className={`${inputCls} min-h-[200px] resize-y text-[13px] leading-relaxed`}
              value={form.instructions}
              onChange={(e) => setForm({ ...form, instructions: e.target.value })}
              placeholder="Mô tả chi tiết AI cần làm gì, không được làm gì, format output..."
            />
            <p className="text-[11px] text-[var(--bf-ink3)] mt-1">Prompt được gửi kèm mỗi lần AI thực hiện. Viết rõ ràng, cụ thể.</p>
          </div>

          <div className="flex items-center gap-3">
            <Toggle value={form.requires_approval} onChange={(v) => setForm({ ...form, requires_approval: v })} />
            <span className="font-semibold text-[13px]">Người dùng phải xác nhận kết quả</span>
          </div>

          <div className="flex items-center gap-3">
            <Toggle value={form.is_active} onChange={(v) => setForm({ ...form, is_active: v })} />
            <span className="font-semibold text-[13px]">Đang áp dụng</span>
          </div>
        </div>

        <div className="flex gap-2 justify-end mt-6 pt-[18px] border-t border-[var(--bf-line)]">
          <button onClick={onClose} className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-card)] text-[var(--bf-ink)] shadow-[inset_0_0_0_1.3px_var(--bf-n2)] hover:bg-[var(--bf-inv)] hover:text-white hover:shadow-none transition-all">
            Quay lại
          </button>
          <button
            onClick={() => saveMutation.mutate()}
            disabled={!form.name || !form.instructions || saveMutation.isPending}
            className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all disabled:opacity-45 disabled:pointer-events-none"
          >
            {saveMutation.isPending ? <Loader2 className="size-[16px] animate-spin" /> : <Save className="size-[16px]" />}
            {isNew ? "Thêm mới" : "Lưu thay đổi"}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function AITasksPage() {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<AITask | "new" | null>(null);

  const { data: tasks, isLoading } = useQuery<AITask[]>({
    queryKey: ["ai-tasks"],
    queryFn: async () => (await apiClient.get("/ai-tasks")).data,
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => apiClient.delete(`/ai-tasks/${id}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["ai-tasks"] }),
  });

  // LLM Provider
  const providerQuery = useQuery<LLMProviderInfo>({
    queryKey: ["llm-provider"],
    queryFn: async () => (await apiClient.get("/monitoring/llm-provider")).data,
  });

  const switchStepMutation = useMutation({
    mutationFn: async ({ step, provider }: { step: string; provider: string }) =>
      (await apiClient.post("/monitoring/llm-provider", { step, provider })).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["llm-provider"] }),
  });

  const switchDefaultMutation = useMutation({
    mutationFn: async (provider: string) =>
      (await apiClient.post("/monitoring/llm-provider/default", { provider })).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["llm-provider"] }),
  });

  const prov = providerQuery.data;

  return (
    <div className="flex flex-col gap-[14px]">
      {/* Header */}
      <div className="flex items-end gap-[14px] flex-wrap">
        <div className="flex-1 min-w-[280px]">
          <h1>Cấu hình AI</h1>
          <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
            Chọn nhà cung cấp LLM và cấu hình prompt cho từng bước phân tích.
          </p>
        </div>
        <button
          onClick={() => setEditing("new")}
          className="inline-flex items-center justify-center gap-2 min-h-[42px] px-[18px] rounded-full font-bold text-[13.5px] bg-[var(--bf-g)] text-white hover:bg-[var(--bf-inv)] transition-all cursor-pointer"
        >
          <Plus className="size-[16px]" />
          Thêm nhiệm vụ
        </button>
      </div>

      {/* LLM Provider Card */}
      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <header className="flex items-center gap-2 mb-4">
          <Server className="size-4 text-[var(--bf-g)]" />
          <h2 className="text-[15px] font-bold tracking-[-0.01em]">Nhà cung cấp LLM</h2>
        </header>

        {providerQuery.isLoading ? (
          <Loader2 className="size-5 animate-spin text-[var(--bf-ink3)]" />
        ) : prov ? (
          <div className="space-y-4">
            {/* Default provider */}
            <div className="flex items-center gap-3">
              <span className="text-[13px] font-semibold text-[var(--bf-ink2)]">Mặc định:</span>
              <div className="inline-flex gap-[3px] bg-[var(--bf-soft)] rounded-full p-1">
                {["gemini", "smartbot"].map((p) => (
                  <button
                    key={p}
                    onClick={() => switchDefaultMutation.mutate(p)}
                    disabled={switchDefaultMutation.isPending || (p === "gemini" && !prov.gemini_configured) || (p === "smartbot" && !prov.smartbot_configured)}
                    className={`px-4 py-1.5 rounded-full text-[12.5px] font-bold transition-all cursor-pointer disabled:opacity-40 ${
                      prov.default_provider === p ? "bg-[var(--bf-g)] text-white" : "text-[var(--bf-ink2)] hover:bg-[var(--bf-inv)] hover:text-white"
                    }`}
                  >
                    {p === "gemini" ? "Gemini" : "SmartBot"}
                  </button>
                ))}
              </div>
              <span className="text-[12px] text-[var(--bf-ink3)] font-medium">
                Gemini: {prov.gemini_context_limit} · SmartBot: {prov.smartbot_context_limit}
              </span>
            </div>

            {/* Per-step config */}
            <div className="rounded-[14px] bg-[var(--bf-soft)] p-4">
              <p className="text-[12px] font-bold text-[var(--bf-ink3)] mb-3">CẤU HÌNH TỪNG BƯỚC</p>
              <div className="space-y-2">
                {Object.entries(prov.steps).map(([stepKey, stepInfo]) => (
                  <div key={stepKey} className="flex items-center gap-3 py-1.5">
                    <span className="text-[13px] font-semibold w-[200px] shrink-0">{stepInfo.label}</span>
                    <div className="inline-flex gap-[2px] bg-[var(--bf-card)] rounded-full p-0.5">
                      {stepInfo.supports.map((p) => (
                        <button
                          key={p}
                          onClick={() => switchStepMutation.mutate({ step: stepKey, provider: p })}
                          disabled={switchStepMutation.isPending}
                          className={`px-3 py-1 rounded-full text-[11.5px] font-bold transition-all cursor-pointer ${
                            stepInfo.provider === p
                              ? "bg-[var(--bf-g)] text-white"
                              : "text-[var(--bf-ink3)] hover:bg-[var(--bf-n1)]"
                          }`}
                        >
                          {p === "gemini" ? "Gemini" : "SmartBot"}
                        </button>
                      ))}
                    </div>
                    {stepInfo.supports.length === 1 && (
                      <span className="text-[11px] text-[var(--bf-amt)] font-semibold">chỉ hỗ trợ {stepInfo.supports[0]}</span>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {(switchStepMutation.isSuccess || switchDefaultMutation.isSuccess) && (
              <p className="text-[12.5px] font-semibold text-[var(--bf-g)]">
                Đã lưu. Áp dụng cho phân tích tiếp theo.
              </p>
            )}
          </div>
        ) : null}
      </div>

      {/* AI Tasks header */}
      <div className="flex items-center gap-2 mt-2">
        <Sparkles className="size-4 text-[var(--bf-vit)]" />
        <h2 className="text-[15px] font-bold tracking-[-0.01em]">Nhiệm vụ AI</h2>
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="size-6 animate-spin text-[var(--bf-ink3)]" />
          </div>
        ) : !tasks || tasks.length === 0 ? (
          <div className="text-center py-[44px]">
            <div className="bf-orb mx-auto mb-4" />
            <h2 className="text-[17px] font-bold mb-[6px]">Chưa có nhiệm vụ AI</h2>
            <p className="text-[var(--bf-ink2)]">Thêm nhiệm vụ để cấu hình AI pipeline.</p>
          </div>
        ) : (
          <div className="space-y-[8px]">
            {tasks.map((task) => (
              <div key={task.id} className="flex items-start gap-3 p-[14px] rounded-[16px] bg-[var(--bf-soft)] hover:bg-[var(--bf-n1)] transition-colors group cursor-pointer" onClick={() => setEditing(task)}>
                <div className="w-[38px] h-[38px] rounded-full bg-[var(--bf-g2)] grid place-items-center shrink-0 mt-0.5">
                  <Sparkles className="size-[16px] text-[var(--bf-g)]" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap mb-1">
                    <span className="font-bold text-[14px]">{task.name}</span>
                    <span className="text-[11.5px] font-bold rounded-full px-[9px] py-[2px] bg-[var(--bf-vibg)] text-[var(--bf-vit)]">{task.model_name}</span>
                    <span className="text-[11.5px] font-bold rounded-full px-[9px] py-[2px] bg-[var(--bf-n1)] text-[var(--bf-n1t)]">{task.reasoning_mode}</span>
                    {task.is_active ? (
                      <span className="text-[11.5px] font-bold rounded-full px-[9px] py-[2px] bg-[var(--bf-g2)] text-[var(--bf-gd)]">Bật</span>
                    ) : (
                      <span className="text-[11.5px] font-bold rounded-full px-[9px] py-[2px] bg-[var(--bf-redbg)] text-[var(--bf-redt)]">Tắt</span>
                    )}
                    {task.requires_approval && (
                      <span className="text-[11.5px] font-bold rounded-full px-[9px] py-[2px] bg-[var(--bf-ambg)] text-[var(--bf-amt)]">Cần duyệt</span>
                    )}
                  </div>
                  <p className="text-[12px] text-[var(--bf-ink3)] font-medium leading-relaxed whitespace-pre-line" style={{ display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>
                    {task.instructions}
                  </p>
                </div>
                <button
                  onClick={(e) => { e.stopPropagation(); if (confirm("Xóa nhiệm vụ này?")) deleteMutation.mutate(task.id); }}
                  className="w-[30px] h-[30px] rounded-full grid place-items-center opacity-0 group-hover:opacity-100 hover:bg-[var(--bf-red)] hover:text-white transition-all text-[var(--bf-ink3)]"
                >
                  <Trash2 className="size-[13px]" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {editing !== null && (
        <EditModal
          task={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={() => queryClient.invalidateQueries({ queryKey: ["ai-tasks"] })}
        />
      )}
    </div>
  );
}
