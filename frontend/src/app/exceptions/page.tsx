"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Button,
  Card,
  CardBody,
  Tab,
  Tabs,
} from "@heroui/react";
import { AlertTriangle, ExternalLink, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatCurrency, formatDateTime } from "@/lib/format";
import type { ExceptionItem } from "@/types/api";

function suggestedResolution(item: ExceptionItem): string {
  const val = item.validation_status;
  if (val === "requires_clarification") {
    return "Follow up in Conversations or edit draft items once customer confirms product/unit.";
  }
  if (val === "partially_available") {
    return "Confirm available quantity with customer or adjust draft quantity.";
  }
  if (val === "source_unavailable") {
    return "Verify inventory freshness timestamp or missing price list entry before re-validating.";
  }
  if (val === "requires_human_review") {
    return "Resolve customer identification / conflict or inspect Order Detail.";
  }
  if (item.workflow_state === "failed" || item.workflow_state === "blocked") {
    return "Inspect workflow timeline for integration or transaction error details.";
  }
  return "Open Order Detail to inspect validation reasons and resolve the blocker.";
}

export default function ExceptionsPage() {
  const { token } = useAuth();
  const [items, setItems] = useState<ExceptionItem[]>([]);
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadExceptions = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.getDashboardExceptions(token, 100, 0);
      setItems(res.items);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load exceptions");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadExceptions();
  }, [loadExceptions]);

  const filtered =
    filter === "all" ? items : items.filter((item) => item.workflow_state === filter);

  return (
    <AppShell
      title="Exceptions"
      subtitle="Workflows blocked by ambiguity, stock limits, customer conflicts, or integration errors"
      actions={
        <Button
          size="sm"
          variant="bordered"
          startContent={<RefreshCw className="h-3.5 w-3.5" />}
          onPress={loadExceptions}
          isLoading={loading}
        >
          Refresh
        </Button>
      }
    >
      <div className="space-y-4">
        <Tabs
          aria-label="Exception state filter"
          selectedKey={filter}
          onSelectionChange={(k) => setFilter(String(k))}
          variant="underlined"
          color="primary"
        >
          <Tab key="all" title={`All (${items.length})`} />
          <Tab key="human_required" title="Human Required" />
          <Tab key="waiting_for_customer" title="Waiting for Customer" />
          <Tab key="blocked" title="Blocked" />
          <Tab key="failed" title="Failed" />
        </Tabs>

        {loading && items.length === 0 ? (
          <LoadingState message="Loading exceptions…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadExceptions} />
        ) : filtered.length === 0 ? (
          <EmptyState
            title="No exceptions in this view"
            description="No orders are currently stalled or waiting on exception handling."
          />
        ) : (
          <div className="space-y-3">
            {filtered.map((item) => (
              <Card key={item.order_task_id} shadow="sm" className="border border-divider bg-content1 transition hover:border-primary/40">
                <CardBody className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
                  <div className="space-y-2 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" />
                      <Link
                        href={`/orders/${item.order_task_id}`}
                        className="font-mono text-sm font-semibold text-[#0F4C81] hover:underline"
                      >
                        {item.task_number}
                      </Link>
                      <StatusBadge status={item.workflow_state} />
                      <StatusBadge status={item.validation_status} />
                    </div>
                    <p className="text-sm font-medium text-slate-900">
                      {item.customer_name ?? "Unidentified Customer"}
                      {item.attention_reason ? ` — ${item.attention_reason}` : ""}
                    </p>
                    <p className="text-xs text-slate-600">
                      <span className="font-semibold text-slate-700">Suggested action:</span>{" "}
                      {suggestedResolution(item)}
                    </p>
                  </div>

                  <div className="flex shrink-0 flex-row items-center justify-between gap-4 sm:flex-col sm:items-end">
                    <div className="text-left sm:text-right">
                      <p className="font-mono text-sm font-semibold text-slate-900">
                        {formatCurrency(item.total_amount)}
                      </p>
                      <p className="text-[11px] text-slate-400">
                        Updated {formatDateTime(item.updated_at)}
                      </p>
                    </div>
                    <Button
                      as={Link}
                      href={`/orders/${item.order_task_id}`}
                      size="sm"
                      color="primary"
                      variant="flat"
                      endContent={<ExternalLink className="h-3.5 w-3.5" />}
                    >
                      Resolve Order
                    </Button>
                  </div>
                </CardBody>
              </Card>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
