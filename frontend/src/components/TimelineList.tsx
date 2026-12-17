"use client";

import React from "react";
import { Bot, User, UserCheck } from "lucide-react";
import { formatDateTime } from "@/lib/format";
import type { TimelineEntry } from "@/types/api";

function ActorBadge({ actorType }: { actorType: string }) {
  const normalized = actorType.toLowerCase();
  if (normalized === "agent") {
    return (
      <span className="inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-0.5 text-[10px] font-semibold text-default-600">
        <Bot className="h-3 w-3" />
        Asisten AI
      </span>
    );
  }
  if (normalized === "user") {
    return (
      <span className="inline-flex items-center gap-1 rounded-sm border border-primary bg-primary-50 px-2 py-0.5 text-[10px] font-semibold text-primary-700">
        <UserCheck className="h-3 w-3" />
        Operator
      </span>
    );
  }
  if (normalized === "customer") {
    return (
      <span className="inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-0.5 text-[10px] font-semibold text-default-600">
        <User className="h-3 w-3" />
        Pelanggan
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-0.5 text-[10px] font-semibold text-default-600">
      <span className="h-3 w-3" />
      Sistem
    </span>
  );
}

export function TimelineList({ entries }: { entries: TimelineEntry[] }) {
  if (entries.length === 0) {
    return <p className="text-xs text-default-500 text-center">Belum ada aktivitas atau audit tercatat.</p>;
  }

  return (
    <ol className="relative space-y-4 border-l border-divider pl-5">
      {entries.map((entry, idx) => (
        <li key={`${entry.occurred_at}-${idx}`} className="relative">
          <span className="absolute -left-[25px] top-2 h-2.5 w-2.5 rounded-full border-2 border-content1 bg-primary" />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-medium text-foreground">
                {entry.title}
              </span>
              <ActorBadge actorType={entry.actor_type} />
              <span className="text-[10px] font-semibold uppercase tracking-wider text-default-400">
                {entry.entry_type}
              </span>
            </div>
            <time className="font-mono text-[11px] text-default-500">
              {formatDateTime(entry.occurred_at)}
            </time>
          </div>
          {(entry.from_state || entry.to_state) && (
            <p className="mt-1 text-xs text-default-600">
              Status:{" "}
              <span className="font-mono text-default-700">
                {entry.from_state ?? "mulai"} &rarr; {entry.to_state ?? "sama"}
              </span>
            </p>
          )}
          {Object.keys(entry.details ?? {}).length > 0 && (
            <pre className="mt-1.5 overflow-x-auto rounded-sm border border-divider bg-default-50 p-2.5 font-mono text-[11px] text-default-600">
              {JSON.stringify(entry.details, null, 2)}
            </pre>
          )}
        </li>
      ))}
    </ol>
  );
}
