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

// Libadwaita-style subtle badges: colored text on very light background
const STATUS_CONFIG: Record<string, { color: string; bgColor: string }> = {
  completed: { color: "#388E3C", bgColor: "#E8F5E9" },
  valid: { color: "#388E3C", bgColor: "#E8F5E9" },
  confirmed: { color: "#388E3C", bgColor: "#E8F5E9" },
  approved: { color: "#388E3C", bgColor: "#E8F5E9" },
  active: { color: "#388E3C", bgColor: "#E8F5E9" },
  delivered: { color: "#388E3C", bgColor: "#E8F5E9" },
  read: { color: "#388E3C", bgColor: "#E8F5E9" },
  quotation_ready: { color: "#2E7D32", bgColor: "#E8F5E9" },
  sent: { color: "#2E7D32", bgColor: "#E8F5E9" },
  open: { color: "#2E7D32", bgColor: "#E8F5E9" },
  agent: { color: "#4A4A4A", bgColor: "#F5F5F5" },
  user: { color: "#2E7D32", bgColor: "#E8F5E9" },
  customer: { color: "#388E3C", bgColor: "#E8F5E9" },
  waiting_customer: { color: "#F57C00", bgColor: "#FFF3E0" },
  waiting_for_customer: { color: "#F57C00", bgColor: "#FFF3E0" },
  waiting_for_approval: { color: "#F57C00", bgColor: "#FFF3E0" },
  pending: { color: "#F57C00", bgColor: "#FFF3E0" },
  requires_clarification: { color: "#F57C00", bgColor: "#FFF3E0" },
  partially_available: { color: "#F57C00", bgColor: "#FFF3E0" },
  human_takeover: { color: "#F57C00", bgColor: "#FFF3E0" },
  human_required: { color: "#D32F2F", bgColor: "#FFEBEE" },
  blocked: { color: "#D32F2F", bgColor: "#FFEBEE" },
  failed: { color: "#D32F2F", bgColor: "#FFEBEE" },
  invalid: { color: "#D32F2F", bgColor: "#FFEBEE" },
  rejected: { color: "#D32F2F", bgColor: "#FFEBEE" },
  requires_human_review: { color: "#D32F2F", bgColor: "#FFEBEE" },
  source_unavailable: { color: "#D32F2F", bgColor: "#FFEBEE" },
  uncertain: { color: "#F57C00", bgColor: "#FFF3E0" },
  cancelled: { color: "#7A7A7A", bgColor: "#F5F5F5" },
  expired: { color: "#7A7A7A", bgColor: "#F5F5F5" },
  superseded: { color: "#7A7A7A", bgColor: "#F5F5F5" },
  closed: { color: "#7A7A7A", bgColor: "#F5F5F5" },
  draft: { color: "#7A7A7A", bgColor: "#F5F5F5" },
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
  const config = STATUS_CONFIG[normalized] ?? {
    color: "#7A7A7A",
    bgColor: "#F5F5F5",
  };
  return (
    <Chip
      size={size}
      color="default"
      variant="flat"
      startContent={statusIcon(normalized)}
      className="font-medium"
      style={{ color: config.color, backgroundColor: config.bgColor }}
    >
      {label ?? formatHumanStatus(status)}
    </Chip>
  );
}
