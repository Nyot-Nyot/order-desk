"use client";

import React from "react";
import { Chip } from "@heroui/react";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Clock,
  ShieldAlert,
  UserCheck,
  XCircle,
} from "lucide-react";
import { formatHumanStatus } from "@/lib/format";

type ChipColor = "default" | "primary" | "secondary" | "success" | "warning" | "danger";

const STATUS_COLOR_MAP: Record<string, ChipColor> = {
  completed: "success",
  valid: "success",
  confirmed: "success",
  approved: "success",
  active: "success",
  delivered: "success",
  read: "success",
  quotation_ready: "primary",
  sent: "primary",
  open: "primary",
  agent: "secondary",
  user: "primary",
  customer: "success",
  waiting_customer: "warning",
  waiting_for_customer: "warning",
  waiting_for_approval: "warning",
  pending: "warning",
  requires_clarification: "warning",
  partially_available: "warning",
  human_takeover: "warning",
  human_required: "danger",
  blocked: "danger",
  failed: "danger",
  invalid: "danger",
  rejected: "danger",
  requires_human_review: "danger",
  source_unavailable: "danger",
  uncertain: "warning",
  cancelled: "default",
  expired: "default",
  superseded: "default",
  closed: "default",
  draft: "default",
};

function statusIcon(normalized: string): React.ReactNode {
  if (
    normalized === "completed" ||
    normalized === "valid" ||
    normalized === "confirmed" ||
    normalized === "approved" ||
    normalized === "active"
  ) {
    return <CheckCircle2 className="h-3 w-3" />;
  }
  if (normalized === "open" || normalized === "agent") {
    return <Bot className="h-3 w-3" />;
  }
  if (normalized === "human_takeover") {
    return <UserCheck className="h-3 w-3" />;
  }
  if (
    normalized === "waiting_customer" ||
    normalized === "waiting_for_customer" ||
    normalized === "waiting_for_approval" ||
    normalized === "pending" ||
    normalized === "requires_clarification" ||
    normalized === "partially_available"
  ) {
    return <Clock className="h-3 w-3" />;
  }
  if (normalized === "human_required" || normalized === "requires_human_review") {
    return <ShieldAlert className="h-3 w-3" />;
  }
  if (normalized === "failed" || normalized === "invalid" || normalized === "rejected") {
    return <XCircle className="h-3 w-3" />;
  }
  if (normalized === "blocked" || normalized === "source_unavailable" || normalized === "uncertain") {
    return <AlertTriangle className="h-3 w-3" />;
  }
  return undefined;
}

export function StatusBadge({
  status,
  label,
  size = "sm",
}: {
  status: string;
  label?: string;
  size?: "sm" | "md";
}) {
  const normalized = status.toLowerCase();
  const color = STATUS_COLOR_MAP[normalized] ?? "default";
  return (
    <Chip
      size={size}
      color={color}
      variant="flat"
      startContent={statusIcon(normalized)}
      className="font-medium"
    >
      {label ?? formatHumanStatus(status)}
    </Chip>
  );
}
