"use client";

import { useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import Link from "next/link";
import { SHOW_BID_PLANNING, SHOW_STATIC_SETTINGS, STATIC_SETTINGS_PAGES } from "@/lib/features";
import { useAuth } from "@/hooks/use-auth";
import {
  LayoutDashboard, Search, CircleCheckBig, BarChart3, FolderOpen,
  Building2, GitBranch, Users, Settings, LogOut, Menu, Loader2, X,
  ChevronRight, List, Filter, Link2, Clock, Stamp, FileCheck, Bell,
  User, DollarSign, Sparkles, Shield, FileText,
} from "lucide-react";
import { cn } from "cn";

interface SubItem { label: string; href: string; icon: React.ReactNode; }
interface NavItem { label: string; href: string; icon: React.ReactNode; badge?: number; adminOnly?: boolean; subs?: SubItem[]; }
interface NavGroup { title: string; items: NavItem[]; }

const allNavGroups: NavGroup[] = [
  {
    title: "Vận hành",
    items: [
      { label: "Tổng quan", href: "/dashboard", icon: <LayoutDashboard className="size-[18px]" /> },
      { label: "Hồ sơ năng lực", href: "/company", icon: <CircleCheckBig className="size-[18px]" /> },
      { label: "Danh sách gói thầu", href: "/tenders", icon: <Search className="size-[18px]" /> },
      ...(SHOW_BID_PLANNING ? [{ label: "Chiến lược đề xuất", href: "/portfolio", icon: <BarChart3 className="size-[18px]" /> }] : []),
    ],
  },
  {
    title: "Cấu hình",
    items: [
      {
        label: "Doanh nghiệp", href: "/settings/company", icon: <Building2 className="size-[18px]" />,
        subs: [
          { label: "Thông tin doanh nghiệp", href: "/settings/company", icon: <Building2 className="size-[16px]" /> },
          { label: "Danh mục dùng chung", href: "/settings/company/categories", icon: <List className="size-[16px]" /> },
          { label: "Bộ lọc cơ hội", href: "/settings/company/filter", icon: <Filter className="size-[16px]" /> },
          { label: "Nguồn dữ liệu", href: "/settings/company/sources", icon: <Link2 className="size-[16px]" /> },
          { label: "Lịch quét và chi phí", href: "/settings/company/schedule", icon: <Clock className="size-[16px]" /> },
        ],
      },
      {
        label: "Quy trình", href: "/settings/workflow", icon: <GitBranch className="size-[18px]" />,
        subs: [
          { label: "Quy trình phê duyệt", href: "/settings/workflow", icon: <Stamp className="size-[16px]" /> },
          { label: "Tiêu chí đánh giá", href: "/settings/workflow/criteria", icon: <FileCheck className="size-[16px]" /> },
          { label: "Tài liệu luôn phải nộp", href: "/settings/workflow/documents", icon: <FileText className="size-[16px]" /> },
          { label: "Thông báo và nhắc hạn", href: "/settings/workflow/notifications", icon: <Bell className="size-[16px]" /> },
        ],
      },
      ...(SHOW_BID_PLANNING ? [
        {
          label: "Nguồn lực", href: "/settings/resources", icon: <Users className="size-[18px]" />,
          subs: [
            { label: "Nhân lực dự thầu", href: "/settings/resources", icon: <User className="size-[16px]" /> },
            { label: "Đơn giá chi phí", href: "/settings/resources/pricing", icon: <DollarSign className="size-[16px]" /> },
          ],
        }] : []),
      {
        label: "Quản trị", href: "/admin/users", icon: <Settings className="size-[18px]" />, adminOnly: true,
        subs: [
          { label: "Quản lý gói thầu", href: "/tenders/manage", icon: <FolderOpen className="size-[16px]" /> },
          { label: "Nhiệm vụ AI", href: "/settings/ai", icon: <Sparkles className="size-[16px]" /> },
          { label: "Người dùng", href: "/admin/users", icon: <Users className="size-[16px]" /> },
          { label: "Vai trò và quyền", href: "/settings/roles", icon: <Shield className="size-[16px]" /> },
          { label: "Nhật ký thay đổi", href: "/settings/audit", icon: <Clock className="size-[16px]" /> },
        ],
      },
    ],
  },
];

const isShown = (href: string) => SHOW_STATIC_SETTINGS || !STATIC_SETTINGS_PAGES.includes(href);

/** Bỏ các mục đang ẩn; mục cha bị ẩn bớt mục con thì đưa các mục còn lại lên làm mục chính. */
const navGroups: NavGroup[] = allNavGroups.map((group): NavGroup => ({
  ...group,
  items: group.items.flatMap((item): NavItem[] => {
    if (!item.subs) return isShown(item.href) ? [item] : [];
    const subs = item.subs.filter((sub) => isShown(sub.href));
    if (subs.length === item.subs.length) return [item];
    return subs.map((sub) => ({ ...sub, adminOnly: item.adminOnly }));
  }),
}));

function getInitials(name: string): string {
  return name.split(" ").map((w) => w[0]).join("").toUpperCase().slice(0, 2);
}

function BidFusionIcon() {
  return (
    <div className="w-[34px] h-[34px] rounded-[11px] bg-[var(--bf-g)] grid place-items-center flex-shrink-0">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
        <g transform="translate(1 1) scale(.917)" fill="#fff">
          <path opacity=".62" d="M4.5 3h7.75a5 5 0 010 10H4.5z" />
          <path d="M4.5 10.5h9.75a5.25 5.25 0 010 10.5H4.5z" />
        </g>
      </svg>
    </div>
  );
}

function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const { isAdmin } = useAuth();
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  return (
    <nav className="flex flex-col gap-0.5">
      {navGroups.map((group) => {
        const visibleItems = group.items.filter((item) => !item.adminOnly || isAdmin);
        if (visibleItems.length === 0) return null;

        return (
          <div key={group.title}>
            <p className="px-3 pt-[14px] pb-[6px] text-[12.5px] font-semibold text-[var(--bf-ink3)]">
              {group.title}
            </p>
            {visibleItems.map((item) => {
              const hasSubs = item.subs && item.subs.length > 0;
              const isExpanded = expanded[item.label] || (hasSubs && item.subs!.some(s => pathname.startsWith(s.href)));
              const allHrefs = navGroups.flatMap(g => g.items.filter(i => !i.subs).map(i => i.href));
              const bestMatch = allHrefs
                .filter(h => pathname === h || pathname.startsWith(h + "/"))
                .sort((a, b) => b.length - a.length)[0];
              const isActive = !hasSubs && item.href === bestMatch;

              if (hasSubs) {
                return (
                  <div key={item.label}>
                    <button
                      onClick={() => setExpanded(prev => ({ ...prev, [item.label]: !prev[item.label] }))}
                      className={cn(
                        "flex items-center gap-[10px] w-full px-3 py-[9px] rounded-full font-semibold text-[13.5px] transition-all duration-150 mb-[2px] text-left",
                        isExpanded
                          ? "text-[var(--bf-ink)]"
                          : "text-[var(--bf-ink2)] hover:bg-[var(--bf-inv)] hover:text-white"
                      )}
                    >
                      {item.icon}
                      <span className="flex-1">{item.label}</span>
                      <ChevronRight className={cn("size-[14px] text-[var(--bf-n2)] transition-transform duration-200", isExpanded && "rotate-90")} />
                    </button>
                    {isExpanded && (
                      <div className="ml-5 pl-[10px] border-l-[1.5px] border-[var(--bf-line)] mb-[6px] space-y-[2px]">
                        {item.subs!.map((sub) => {
                          const subActive = pathname === sub.href;
                          return (
                            <Link
                              key={sub.href}
                              href={sub.href}
                              onClick={onNavigate}
                              className={cn(
                                "flex items-center gap-[8px] px-3 py-[7px] rounded-full font-medium text-[13px] transition-all duration-150",
                                subActive
                                  ? "bg-[var(--bf-g)] text-white"
                                  : "text-[var(--bf-ink2)] hover:bg-[var(--bf-inv)] hover:text-white"
                              )}
                            >
                              {sub.icon}
                              {sub.label}
                            </Link>
                          );
                        })}
                      </div>
                    )}
                  </div>
                );
              }

              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={onNavigate}
                  className={cn(
                    "flex items-center gap-[10px] w-full px-3 py-[9px] rounded-full font-semibold text-[13.5px] relative transition-all duration-150 mb-[2px]",
                    isActive
                      ? "bg-[var(--bf-g)] text-white"
                      : "text-[var(--bf-ink2)] hover:bg-[var(--bf-inv)] hover:text-white"
                  )}
                >
                  {item.icon}
                  <span className="flex-1">{item.label}</span>
                  {item.badge != null && item.badge > 0 && (
                    <span className={cn(
                      "ml-auto text-[11.5px] font-bold min-w-[20px] text-center rounded-full px-1.5 py-[1px]",
                      isActive ? "bg-white/20 text-white" : "bg-[var(--bf-inv)] text-white"
                    )}>
                      {item.badge}
                    </span>
                  )}
                </Link>
              );
            })}
          </div>
        );
      })}
    </nav>
  );
}

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { user, token, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [mounted, setMounted] = useState(false);

  useEffect(() => setMounted(true), []);

  useEffect(() => {
    if (mounted && !token) {
      router.replace("/login");
    }
  }, [token, router, mounted]);

  if (!mounted || !token) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--bf-bg)]">
        <Loader2 className="size-6 animate-spin text-[var(--bf-ink3)]" />
      </div>
    );
  }

  function handleLogout() {
    logout();
    router.replace("/login");
  }

  return (
    <div className="min-h-screen bg-[var(--bf-bg)]">
      {/* Desktop sidebar */}
      <aside
        className="hidden lg:flex flex-col fixed z-30 top-[14px] left-[14px] bottom-[14px] w-[252px] bg-[var(--bf-card)] rounded-[22px] p-4 px-3 overflow-y-auto"
        style={{ scrollbarWidth: "none" }}
      >
        <div className="flex items-center gap-[10px] px-2 pt-[2px] pb-4">
          <BidFusionIcon />
          <span className="font-bold text-[17px] tracking-[-0.02em]">BidFusion</span>
        </div>
        <div className="flex-1"><SidebarNav /></div>
      </aside>

      {/* Mobile sidebar overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setMobileOpen(false)} />
          <aside className="absolute top-[14px] left-[14px] bottom-[14px] w-[252px] bg-[var(--bf-card)] rounded-[22px] p-4 px-3 overflow-y-auto shadow-xl" style={{ scrollbarWidth: "none" }}>
            <div className="flex items-center gap-[10px] px-2 pt-[2px] pb-4">
              <BidFusionIcon />
              <span className="font-bold text-[17px] tracking-[-0.02em]">BidFusion</span>
              <button onClick={() => setMobileOpen(false)} className="ml-auto w-[34px] h-[34px] rounded-full inline-grid place-items-center hover:bg-[var(--bf-inv)] hover:text-white transition-colors">
                <X className="size-[18px]" />
              </button>
            </div>
            <SidebarNav onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      {/* Main content */}
      <div className="lg:ml-[280px] max-w-[1500px] px-[22px] lg:px-[14px] pb-[60px]">
        {/* Top bar */}
        <header className="flex items-center gap-[10px] sticky top-0 pt-[14px] pb-2 -mt-[14px] z-20" style={{ background: "linear-gradient(var(--bf-bg) 82%, transparent)" }}>
          <button className="lg:hidden flex items-center justify-center gap-2 bg-[var(--bf-card)] rounded-full h-[44px] px-4 font-semibold text-[13.5px]" onClick={() => setMobileOpen(true)}>
            <Menu className="size-[18px]" />
          </button>

          {/* Search */}
          <div className="flex-1 max-w-[420px] flex items-center gap-2 bg-[var(--bf-card)] rounded-full h-[44px] px-4">
            <Search className="size-[18px] text-[var(--bf-ink3)]" />
            <input className="bg-transparent outline-none w-full font-medium text-[13.5px]" placeholder="Tìm gói thầu, hợp đồng, nhân sự" />
          </div>

          <div className="flex-1" />

          {/* User */}
          {user && (
            <div className="relative">
              <button
                onClick={() => setUserMenuOpen(!userMenuOpen)}
                className="flex items-center gap-2 bg-[var(--bf-card)] rounded-full h-[44px] px-4 font-semibold text-[13.5px] hover:bg-[var(--bf-inv)] hover:text-white transition-colors"
              >
                <div className="w-[30px] h-[30px] rounded-full bg-[var(--bf-inv)] text-white grid place-items-center text-[12px] font-bold">
                  {getInitials(user.full_name)}
                </div>
                <span className="hidden sm:block">{user.full_name}</span>
              </button>
              {userMenuOpen && (
                <div className="absolute right-0 top-[52px] w-[280px] bg-[var(--bf-card)] rounded-[18px] p-2 shadow-[0_18px_50px_rgba(0,0,0,.16)] z-50">
                  <div className="px-[10px] py-[6px] text-[12.5px] text-[var(--bf-ink3)]">
                    {user.email}
                  </div>
                  <button
                    onClick={handleLogout}
                    className="flex gap-[10px] items-center w-full text-left px-[10px] py-[9px] rounded-[12px] font-semibold text-[13px] hover:bg-[var(--bf-inv)] hover:text-white transition-colors"
                  >
                    <LogOut className="size-[18px]" />
                    Đăng xuất
                  </button>
                </div>
              )}
            </div>
          )}
        </header>

        <main className="min-h-[70vh] pt-[22px]">
          {children}
        </main>
      </div>
    </div>
  );
}
