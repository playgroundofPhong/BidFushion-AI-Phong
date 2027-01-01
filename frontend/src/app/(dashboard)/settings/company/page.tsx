"use client";

import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/hooks/use-auth";
import apiClient from "@/lib/api-client";
import { Building2, Loader2 } from "lucide-react";

interface Company {
  id: string;
  name: string;
  tax_code: string | null;
  representative: string | null;
  representative_title: string | null;
  address: string | null;
  phone?: string | null;
  email?: string | null;
}

export default function CompanySettingsPage() {
  const { user } = useAuth();
  const companiesQuery = useQuery<Array<{ id: string }>>({
    queryKey: ["companies", user?.company_id],
    queryFn: async () => (await apiClient.get("/companies")).data,
    enabled: !user?.company_id,
  });

  const companyId = user?.company_id ?? companiesQuery.data?.[0]?.id;

  const companyQuery = useQuery<Company>({
    queryKey: ["company-detail", companyId],
    queryFn: async () => (await apiClient.get(`/companies/${companyId}`)).data,
    enabled: !!companyId,
  });

  if (companiesQuery.isLoading || companyQuery.isLoading) {
    return (
      <div className="flex items-center justify-center py-20">
        <Loader2 className="size-6 animate-spin text-[var(--bf-ink3)]" />
      </div>
    );
  }

  const c = companyQuery.data;

  const fields = [
    { label: "Tên doanh nghiệp", value: c?.name },
    { label: "Mã số thuế", value: c?.tax_code },
    { label: "Người đại diện", value: c?.representative },
    { label: "Chức vụ", value: c?.representative_title },
    { label: "Địa chỉ", value: c?.address },
    { label: "Điện thoại", value: c?.phone },
    { label: "Email", value: c?.email },
  ];

  return (
    <div className="flex flex-col gap-[14px]">
      <div>
        <h1>Thông tin doanh nghiệp</h1>
        <p className="text-[var(--bf-ink2)] font-medium text-[13px] mt-2">
          Thông tin pháp lý và liên hệ của doanh nghiệp.
        </p>
      </div>

      <div className="bg-[var(--bf-card)] rounded-[22px] p-5">
        <div className="flex items-center gap-3 mb-5">
          <div className="w-11 h-11 rounded-[14px] bg-[var(--bf-g2)] grid place-items-center flex-shrink-0">
            <Building2 className="size-5 text-[var(--bf-g)]" />
          </div>
          <h2 className="text-[17px] font-bold tracking-[-0.015em]">Hồ sơ doanh nghiệp</h2>
        </div>

        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-8 gap-y-5">
          {fields.map((f) => (
            <div key={f.label}>
              <dt className="text-[12.5px] font-semibold text-[var(--bf-ink3)] mb-1">{f.label}</dt>
              <dd className="text-[14px] font-semibold">{f.value || "\u2014"}</dd>
            </div>
          ))}
        </dl>
      </div>
    </div>
  );
}
