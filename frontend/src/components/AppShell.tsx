"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Drawer, DrawerBody, DrawerContent, Spinner } from "@heroui/react";
import {
  Activity,
  AlertTriangle,
  Boxes,
  CheckSquare,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Package,
  Settings,
  ShoppingCart,
  Users,
} from "lucide-react";
import cn from "clsx";
import { useAuth } from "@/lib/auth";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  group: "operations" | "master" | "system";
}

const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Ringkasan", icon: LayoutDashboard, group: "operations" },
  { href: "/orders", label: "Pesanan Masuk", icon: ShoppingCart, group: "operations" },
  { href: "/conversations", label: "Percakapan WA", icon: MessageSquare, group: "operations" },
  { href: "/approvals", label: "Persetujuan", icon: CheckSquare, group: "operations" },
  { href: "/exceptions", label: "Perlu Perhatian", icon: AlertTriangle, group: "operations" },
  { href: "/customers", label: "Pelanggan", icon: Users, group: "master" },
  { href: "/products", label: "Produk", icon: Package, group: "master" },
  { href: "/inventory", label: "Stok Barang", icon: Boxes, group: "master" },
  { href: "/activity", label: "Riwayat Aktivitas", icon: Activity, group: "system" },
  { href: "/settings", label: "Pengaturan", icon: Settings, group: "system" },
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
      <div className="flex min-h-screen items-center justify-center bg-background">
        <div className="flex flex-col items-center gap-3">
          <Spinner size="lg" />
          <p className="text-sm text-default-500">Loading OrderDesk workspace…</p>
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
      <p className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-wider text-default-400">
        {heading}
      </p>
      {NAV_ITEMS.filter((item) => item.group === group).map((item) => {
        const Icon = item.icon;
        const isActive =
          item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
        return (
          <button
            key={item.href}
            onClick={() => {
              setMobileOpen(false);
              router.push(item.href);
            }}
            className={cn(
              "w-full flex items-center gap-3 rounded-md px-3 py-2 text-left transition-colors",
              isActive
                ? "bg-primary-50 border border-primary text-primary font-semibold"
                : "text-default-600 hover:bg-default-50 hover:text-foreground"
            )}
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span className="font-medium">{item.label}</span>
          </button>
        );
      })}
    </div>
  );

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-content1 px-3 py-5 border-r border-divider">
      <div className="space-y-6">
        <Link
          href="/"
          onClick={() => setMobileOpen(false)}
          className="flex items-center gap-3 px-2"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-md bg-primary text-sm font-bold text-primary-foreground">
            OD
          </div>
          <div>
            <p className="text-sm font-semibold tracking-tight text-foreground">OrderDesk</p>
            <p className="text-[11px] text-default-500">B2B Order Operations</p>
          </div>
        </Link>

        <nav className="space-y-5" aria-label="Navigasi utama">
          {renderNavGroup("operations", "Operasional")}
          {renderNavGroup("master", "Data Toko")}
          {renderNavGroup("system", "Sistem")}
        </nav>
      </div>

      <div className="space-y-3 pt-4 border-t border-divider">
        <div className="flex items-center gap-2.5 rounded-md bg-default-50 px-2.5 py-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-md bg-primary text-xs font-bold text-primary-foreground shrink-0">
            {user.full_name.replace(/\s*\([^)]*\)/g, "").trim().toUpperCase().slice(0, 2)}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-semibold text-foreground">{user.full_name}</p>
            <p className="truncate text-[11px] text-default-500">{user.email}</p>
          </div>
          <span
            className="inline-flex items-center justify-center rounded-xs px-1.5 py-0.5 text-[10px] font-semibold bg-primary-50 text-primary-700"
          >
            {user.role}
          </span>
        </div>
        <button
          type="button"
          className="focus-ring w-full flex items-center gap-3 rounded-md border border-transparent bg-transparent px-3 py-2 text-left text-xs font-medium text-default-600 hover:bg-default-50 hover:text-danger transition-colors"
          onClick={handleLogout}
        >
          <LogOut className="h-4 w-4" />
          Keluar
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Skip link */}
      <a
        href="#main-content"
        className="skip-link"
      >
        Lompat ke konten utama
      </a>

      <aside className="hidden w-64 shrink-0 lg:block">
        <div className="sticky top-0 h-screen overflow-y-auto">{sidebarContent}</div>
      </aside>

      <Drawer
        isOpen={mobileOpen}
        onOpenChange={setMobileOpen}
        placement="left"
        size="xs"
        classNames={{ base: "max-w-[17rem]" }}
      >
        <DrawerContent>
          <DrawerBody className="p-0">{sidebarContent}</DrawerBody>
        </DrawerContent>
      </Drawer>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-divider bg-content1/90 backdrop-blur-md">
          <div className="mx-auto flex w-full max-w-[1440px] items-center justify-between gap-4 px-4 py-3 sm:px-6">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                className="focus-ring lg:hidden inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-2 text-default-600 hover:bg-default-50 transition-colors"
                aria-label="Buka navigasi"
                onClick={() => setMobileOpen(true)}
              >
                <Menu className="h-4 w-4" />
              </button>
              <div className="min-w-0">
                <h1 className="truncate text-lg font-semibold tracking-tight text-foreground">
                  {title}
                </h1>
                {subtitle && (
                  <p className="truncate text-xs text-default-500">{subtitle}</p>
                )}
              </div>
            </div>
            {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
          </div>
        </header>

        <main id="main-content" className="mx-auto w-full max-w-[1440px] flex-1 p-4 sm:p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
