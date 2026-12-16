"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Avatar,
  Button,
  Chip,
  Divider,
  Drawer,
  DrawerBody,
  DrawerContent,
  Spinner,
} from "@heroui/react";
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
          <Spinner size="lg" color="primary" />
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
      <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-default-400">
        {heading}
      </p>
      {NAV_ITEMS.filter((item) => item.group === group).map((item) => {
        const Icon = item.icon;
        const isActive =
          item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
        return (
          <Button
            key={item.href}
            as={Link}
            href={item.href}
            fullWidth
            size="sm"
            radius="md"
            variant="flat"
            color={isActive ? "primary" : "default"}
            onPress={() => setMobileOpen(false)}
            startContent={<Icon className="h-4 w-4 shrink-0" />}
            className={cn(
              "justify-start font-medium h-9 px-3",
              isActive
                ? "border-l-2 border-primary bg-primary/5 text-foreground font-semibold"
                : "text-default-600 hover:text-foreground hover:bg-default-50"
            )}
          >
            {item.label}
          </Button>
        );
      })}
    </div>
  );

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-content1 px-3 py-5">
      <div className="space-y-6">
        <Link href="/" className="flex items-center gap-3 px-2" onClick={() => setMobileOpen(false)}>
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

        <div className="space-y-3 pt-4">
          <Divider />
          <div className="flex items-center gap-2.5 rounded-md bg-default-50 px-2.5 py-2">
            <Avatar
              name={user.full_name.replace(/\s*\([^)]*\)/g, "").trim()}
              size="sm"
              color="primary"
              className="shrink-0 font-semibold"
            />
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-foreground">{user.full_name}</p>
              <p className="truncate text-[11px] text-default-500">{user.email}</p>
            </div>
            <Chip size="sm" variant="light" color="primary" className="text-[11px]">
              {user.role}
            </Chip>
          </div>
          <Button
            size="sm"
            variant="flat"
            color="default"
            radius="md"
            className="w-full justify-start font-medium text-default-600 hover:text-danger hover:bg-danger-5"
            startContent={<LogOut className="h-4 w-4" />}
            onPress={handleLogout}
          >
            Keluar
          </Button>
        </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      <aside className="hidden w-64 shrink-0 border-r border-divider bg-content1 lg:block">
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
        <header className="sticky top-0 z-30 border-b border-divider bg-content1/85 backdrop-blur-md">
          <div className="mx-auto flex w-full max-w-[1440px] items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
            <div className="flex min-w-0 items-center gap-3">
              <Button
                isIconOnly
                size="sm"
                variant="flat"
                aria-label="Open navigation"
                className="lg:hidden"
                onPress={() => setMobileOpen(true)}
              >
                <Menu className="h-4 w-4" />
              </Button>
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

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
