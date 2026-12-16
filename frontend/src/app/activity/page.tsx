"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Button,
  Select,
  SelectItem,
  Table,
  TableBody,
  TableCell,
  TableColumn,
  TableHeader,
  TableRow,
} from "@heroui/react";
import { RefreshCw } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageStates";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDateTime, humanizeSnakeCase } from "@/lib/format";
import type { ActivityItem } from "@/types/api";

export default function ActivityLogsPage() {
  const { token } = useAuth();
  const [entityFilter, setEntityFilter] = useState("all");
  const [logs, setLogs] = useState<ActivityItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadLogs = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.listAuditLogs(token, {
        entity_type: entityFilter === "all" ? undefined : entityFilter,
        limit: 100,
      });
      setLogs(res.items);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load audit logs");
    } finally {
      setLoading(false);
    }
  }, [token, entityFilter]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  return (
    <AppShell
      title="Activity & Audit Logs"
      subtitle="Append-only traceability across AI interpretations, workflow events, and human approvals"
      actions={
        <Button
          size="sm"
          variant="bordered"
          startContent={<RefreshCw className="h-3.5 w-3.5" />}
          onPress={loadLogs}
          isLoading={loading}
        >
          Refresh
        </Button>
      }
    >
      <div className="space-y-4">
        <Select
          aria-label="Filter entity type"
          selectedKeys={[entityFilter]}
          onSelectionChange={(keys) => {
            const first = Array.from(keys)[0];
            if (first) setEntityFilter(String(first));
          }}
          size="sm"
          variant="bordered"
          className="max-w-xs"
        >
          <SelectItem key="all">All Entities</SelectItem>
          <SelectItem key="order_task">Order Task</SelectItem>
          <SelectItem key="quotation">Quotation</SelectItem>
          <SelectItem key="approval">Approval</SelectItem>
          <SelectItem key="sales_order">Sales Order</SelectItem>
          <SelectItem key="conversation">Conversation</SelectItem>
          <SelectItem key="message">Message</SelectItem>
        </Select>

        {loading && logs.length === 0 ? (
          <LoadingState message="Loading audit logs…" />
        ) : error ? (
          <ErrorState message={error} onRetry={loadLogs} />
        ) : logs.length === 0 ? (
          <EmptyState
            title="No audit records yet"
            description="Every workflow transition, approval decision, and sales order creation is appended here."
          />
        ) : (
          <Table
            aria-label="Audit logs table"
            isStriped
            classNames={{
              wrapper: "border border-divider shadow-sm bg-content1 rounded-2xl",
              th: "bg-default-100/80 text-default-600 text-xs font-semibold",
            }}
          >
            <TableHeader>
              <TableColumn>TIMESTAMP</TableColumn>
              <TableColumn>ACTOR</TableColumn>
              <TableColumn>ACTION</TableColumn>
              <TableColumn>ENTITY</TableColumn>
              <TableColumn>DETAILS</TableColumn>
              <TableColumn align="end">ORDER</TableColumn>
            </TableHeader>
            <TableBody>
              {logs.map((log) => (
                <TableRow key={log.id}>
                  <TableCell className="font-mono text-xs text-slate-500 whitespace-nowrap">
                    {formatDateTime(log.created_at)}
                  </TableCell>
                  <TableCell>
                    <StatusBadge status={log.actor_type} label={log.actor_type.toUpperCase()} />
                  </TableCell>
                  <TableCell className="text-sm font-medium text-slate-900">
                    {humanizeSnakeCase(log.action)}
                  </TableCell>
                  <TableCell className="font-mono text-xs text-slate-600">
                    {log.entity_type}:{log.entity_id.slice(0, 18)}
                  </TableCell>
                  <TableCell className="max-w-xs truncate font-mono text-[11px] text-slate-500">
                    {Object.keys(log.details ?? {}).length > 0
                      ? JSON.stringify(log.details)
                      : "—"}
                  </TableCell>
                  <TableCell>
                    {log.order_task_id ? (
                      <Link
                        href={`/orders/${log.order_task_id}`}
                        className="text-xs font-medium text-[#0F4C81] hover:underline"
                      >
                        Open
                      </Link>
                    ) : (
                      <span className="text-xs text-slate-400">—</span>
                    )}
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
