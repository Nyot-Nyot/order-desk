"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Avatar, Button, Chip, Divider, Spinner } from "@heroui/react";
import {
  Activity,
  AlertTriangle,
  CheckSquare,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Package,
  Settings,
  ShoppingCart,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "@/lib/auth";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  group: "operations" | "master" | "system";
}

const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Overview", icon: LayoutDashboard, group: "operations" },
  { href: "/orders", label: "Live Orders", icon: ShoppingCart, group: "operations" },
  { href: "/conversations", label: "Conversations", icon: MessageSquare, group: "operations" },
  { href: "/approvals", label: "Approval Queue", icon: CheckSquare, group: "operations" },
  { href: "/exceptions", label: "Exceptions", icon: AlertTriangle, group: "operations" },
  { href: "/customers", label: "Customers", icon: Users, group: "master" },
  { href: "/products", label: "Products", icon: Package, group: "master" },
  { href: "/activity", label: "Activity Logs", icon: Activity, group: "system" },
  { href: "/settings", label: "Settings", icon: Settings, group: "system" },
];

export function AppShell({
  title,
  subtitle,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, token, isLoading, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (!isLoading && (!token || !user)) {
      router.replace("/login");
    }
  }, [isLoading, token, user, router]);

  if (isLoading || !user || !token) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="flex flex-col items-center gap-3">
          <Spinner size="lg" color="primary" />
          <p className="text-sm text-slate-500">Loading OrderDesk workspace…</p>
        </div>
      </div>
    );
  }

  const handleLogout = async () => {
    await logout();
    router.replace("/login");
  };

  const renderNavGroup = (group: NavItem["group"], heading: string) => (
    <div className="space-y-1">
      <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
        {heading}
      </p>
      {NAV_ITEMS.filter((item) => item.group === group).map((item) => {
        const Icon = item.icon;
        const isActive =
          item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={() => setMobileOpen(false)}
            className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
              isActive
                ? "bg-slate-900 text-white"
                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
            }`}
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span>{item.label}</span>
          </Link>
        );
      })}
    </div>
  );

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-white px-3 py-4">
      <div className="space-y-6">
        <div className="flex items-center justify-between px-2">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0F4C81] text-sm font-bold text-white">
              OD
            </div>
            <div>
              <p className="text-sm font-semibold tracking-tight text-slate-900">OrderDesk</p>
              <p className="text-[11px] text-slate-500">B2B Order Operations</p>
            </div>
          </Link>
          <button
            type="button"
            aria-label="Close navigation"
            className="rounded-md p-1 text-slate-500 hover:bg-slate-100 lg:hidden"
            onClick={() => setMobileOpen(false)}
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="space-y-5">
          {renderNavGroup("operations", "Operations")}
          {renderNavGroup("master", "Master Data")}
          {renderNavGroup("system", "Governance")}
        </nav>
      </div>

      <div className="space-y-3 pt-4">
        <Divider />
        <div className="flex items-center gap-2.5 px-2">
          <Avatar
            name={user.full_name}
            size="sm"
            className="bg-slate-200 text-slate-800 font-semibold shrink-0"
          />
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-semibold text-slate-900">{user.full_name}</p>
            <p className="truncate text-[11px] text-slate-500">{user.email}</p>
          </div>
          <Chip size="sm" variant="flat" color="primary" className="capitalize text-[11px]">
            {user.role}
          </Chip>
        </div>
        <Button
          size="sm"
          variant="light"
          color="danger"
          className="w-full justify-start"
          startContent={<LogOut className="h-4 w-4" />}
          onPress={handleLogout}
        >
          Sign out
        </Button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:block">
        <div className="sticky top-0 h-screen overflow-y-auto">{sidebarContent}</div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/40"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 w-64 border-r border-slate-200 bg-white">
            {sidebarContent}
          </div>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-sm">
          <div className="flex items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                aria-label="Open navigation"
                className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
                onClick={() => setMobileOpen(true)}
              >
                <Menu className="h-5 w-5" />
              </button>
              <div className="min-w-0">
                <h1 className="truncate text-lg font-semibold tracking-tight text-slate-900">
                  {title}
                </h1>
                {subtitle && (
                  <p className="truncate text-xs text-slate-500">{subtitle}</p>
                )}
              </div>
            </div>
            {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
