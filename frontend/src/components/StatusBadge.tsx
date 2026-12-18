"use client";

import React from "react";
import { formatHumanStatus } from "@/lib/format";

// Non-pill badge: 8px radius, colored text on very light background
// No gradients, no glows, no neon borders
const STATUS_CONFIG: Record<string, { variant: "success" | "warning" | "danger" | "muted" }> = {
  completed: { variant: "success" },
  valid: { variant: "success" },
  confirmed: { variant: "success" },
  approved: { variant: "success" },
  active: { variant: "success" },
  delivered: { variant: "success" },
  read: { variant: "success" },
  quotation_ready: { variant: "success" },
  sent: { variant: "success" },
  open: { variant: "success" },
  agent: { variant: "muted" },
  user: { variant: "success" },
  customer: { variant: "success" },
  waiting_customer: { variant: "warning" },
  waiting_for_customer: { variant: "warning" },
  waiting_for_approval: { variant: "warning" },
  pending: { variant: "warning" },
  requires_clarification: { variant: "warning" },
  partially_available: { variant: "warning" },
  human_takeover: { variant: "warning" },
  human_required: { variant: "danger" },
  blocked: { variant: "danger" },
  failed: { variant: "danger" },
  invalid: { variant: "danger" },
  rejected: { variant: "danger" },
  requires_human_review: { variant: "danger" },
  source_unavailable: { variant: "danger" },
  uncertain: { variant: "warning" },
  cancelled: { variant: "muted" },
  expired: { variant: "muted" },
  superseded: { variant: "muted" },
  closed: { variant: "muted" },
  draft: { variant: "muted" },
  available: { variant: "success" },
  out_of_stock: { variant: "danger" },
  stale: { variant: "warning" },
  unrecorded: { variant: "muted" },
};

export function StatusBadge({
  status,
  label,
  size = "sm",
}: {
  status: string;
  label?: string;
  size?: "sm" | "md";
}) {
  const normalized = status.toLowerCase().replaceAll(" ", "_");
  const config = STATUS_CONFIG[normalized] ?? { variant: "muted" };

  return (
    <span
      className={`badge badge-${size} badge-${config.variant}`}
      aria-label={formatHumanStatus(status)}
    >
      {label ?? formatHumanStatus(status)}
    </span>
  );
}
