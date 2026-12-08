"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  Button,
  Chip,
  Input,
  Switch,
  Tab,
  Table,
  TableBody,
  TableCell,
  TableColumn,
  TableHeader,
  TableRow,
  Tabs,
} from "@heroui/react";
import { AlertTriangle, ExternalLink, RefreshCw, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatCurrency, formatDateTime } from "@/lib/format";
import type { OrderTask } from "@/types/api";

const FILTER_TABS = [
  { key: "all", label: "All Orders", state: "" },
  { key: "quotation_ready", label: "Quotation Ready", state: "quotation_ready" },
  { key: "waiting_for_customer", label: "Awaiting Customer", state: "waiting_for_customer" },
  { key: "waiting_for_approval", label: "Awaiting Approval", state: "waiting_for_approval" },
  { key: "human_required", label: "Attention Required", state: "human_required" },
  { key: "completed", label: "Completed", state: "completed" },
  { key: "cancelled", label: "Cancelled", state: "cancelled" },
];

function OrdersListContent() {
  const searchParams = useSearchParams();
  const initialState = searchParams.get("state") || "all";
  const { token } = useAuth();

  const [selectedTab, setSelectedTab] = useState<string>(
    FILTER_TABS.some((t) => t.key === initialState) ? initialState : "all",
  );
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [orders, setOrders] = useState<OrderTask[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [liveRefresh, setLiveRefresh] = useState(true);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search.trim()), 250);
    return () => clearTimeout(timer);
  }, [search]);

  const loadOrders = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    const activeTab = FILTER_TABS.find((t) => t.key === selectedTab);
    try {
      const res = await api.listOrders(token, {
        workflow_state: activeTab?.state || undefined,
        search: debouncedSearch || undefined,
        limit: 100,
      });
      setOrders(res.items);
      setTotal(res.meta.total);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load orders");
    } finally {
      setLoading(false);
    }
  }, [token, selectedTab, debouncedSearch]);

  useEffect(() => {
    void loadOrders();
  }, [loadOrders]);

  useEffect(() => {
    if (!liveRefresh || !token) return;
    const interval = setInterval(() => {
      void loadOrders();
    }, 5000);
    return () => clearInterval(interval);
  }, [liveRefresh, token, loadOrders]);

  return (
    <AppShell
      title="Live Orders"
      subtitle={`${total} order tasks tracked across workflow states`}
      actions={
        <div className="flex items-center gap-3">
          <Switch
            size="sm"
            isSelected={liveRefresh}
            onValueChange={setLiveRefresh}
            color="primary"
          >
            <span className="text-xs font-medium text-default-600">Live 5s</span>
          </Switch>
          <Button
            size="sm"
            variant="bordered"
            startContent={<RefreshCw className="h-3.5 w-3.5" />}
            onPress={loadOrders}
            isLoading={loading}
          >
            Refresh
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <Tabs
            aria-label="Order workflow status filter"
            selectedKey={selectedTab}
            onSelectionChange={(k) => setSelectedTab(String(k))}
            variant="underlined"
            color="primary"
            classNames={{ tabList: "flex-wrap" }}
          >
            {FILTER_TABS.map((tab) => (
              <Tab key={tab.key} title={tab.label} />
            ))}
          </Tabs>

          <Input
            value={search}
            onValueChange={setSearch}
            placeholder="Search order ID or customer…"
            variant="bordered"
            size="sm"
            className="w-full lg:w-72"
            startContent={<Search className="h-4 w-4 text-slate-400" />}
            isClearable
            onClear={() => setSearch("")}
          />
        </div>

        {loading && orders.length === 0 ? (
          <LoadingState message="Loading live orders…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadOrders} />
        ) : orders.length === 0 ? (
          <EmptyState
            title="No orders match this filter"
            description="Adjust the workflow status filter or search query to inspect other order tasks."
          />
        ) : (
          <Table
            aria-label="Live orders table"
            isStriped
            classNames={{
              wrapper: "border border-divider shadow-sm bg-content1 rounded-2xl",
              th: "bg-default-100/80 text-default-600 font-semibold text-xs",
            }}
          >
            <TableHeader>
              <TableColumn>ORDER ID</TableColumn>
              <TableColumn>CUSTOMER</TableColumn>
              <TableColumn>ITEMS</TableColumn>
              <TableColumn>TOTAL</TableColumn>
              <TableColumn>CREATED AT</TableColumn>
              <TableColumn>STATUS</TableColumn>
              <TableColumn align="end">ACTION</TableColumn>
            </TableHeader>
            <TableBody>
              {orders.map((order) => (
                <TableRow key={order.id} className="hover:bg-slate-50/70">
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <Link
                        href={`/orders/${order.id}`}
                        className="font-mono text-xs font-semibold text-[#0F4C81] hover:underline"
                      >
                        {order.task_number}
                      </Link>
                      {order.requires_attention && (
                        <Chip
                          size="sm"
                          color="danger"
                          variant="dot"
                          className="border-none text-[11px]"
                        >
                          Attention
                        </Chip>
                      )}
                    </div>
                  </TableCell>
                  <TableCell>
                    <div>
                      <p className="text-sm font-medium text-slate-900">
                        {order.customer_name ?? "Unidentified Customer"}
                      </p>
                      {order.customer_code && (
                        <p className="font-mono text-[11px] text-slate-500">
                          {order.customer_code}
                        </p>
                      )}
                    </div>
                  </TableCell>
                  <TableCell className="text-sm text-slate-700">
                    {order.draft?.items.length ?? 0} items
                  </TableCell>
                  <TableCell className="font-mono text-sm font-medium text-slate-900">
                    {formatCurrency(order.draft?.total_amount, order.draft?.currency)}
                  </TableCell>
                  <TableCell className="text-xs text-slate-500">
                    {formatDateTime(order.created_at)}
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <StatusBadge status={order.workflow_state} />
                      {order.attention_reason && (
                        <span
                          title={order.attention_reason}
                          className="inline-flex items-center text-amber-600"
                        >
                          <AlertTriangle className="h-3.5 w-3.5" />
                        </span>
                      )}
                    </div>
                  </TableCell>
                  <TableCell>
                    <Button
                      as={Link}
                      href={`/orders/${order.id}`}
                      size="sm"
                      variant="flat"
                      color="primary"
                      endContent={<ExternalLink className="h-3.5 w-3.5" />}
                    >
                      Detail
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </div>
    </AppShell>
  );
}

export default function OrdersPage() {
  return (
    <Suspense fallback={<LoadingState message="Loading orders…" />}>
      <OrdersListContent />
    </Suspense>
  );
}
