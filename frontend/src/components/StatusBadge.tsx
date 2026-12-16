"use client";

import React from "react";
import { Chip } from "@heroui/react";
import { humanizeSnakeCase } from "@/lib/format";

type ChipColor = "default" | "primary" | "secondary" | "success" | "warning" | "danger";

const STATUS_COLOR_MAP: Record<string, ChipColor> = {
  // Workflow & order states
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
    <Chip size={size} color={color} variant="flat" className="font-medium">
      {label ?? humanizeSnakeCase(status)}
    </Chip>
  );
}
