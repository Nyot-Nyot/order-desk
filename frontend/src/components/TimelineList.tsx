"use client";

import React from "react";
import { Chip } from "@heroui/react";
import { Bot, Cpu, User, UserCheck } from "lucide-react";
import { formatDateTime, humanizeSnakeCase } from "@/lib/format";
import type { TimelineEntry } from "@/types/api";

function ActorBadge({ actorType }: { actorType: string }) {
  const normalized = actorType.toLowerCase();
  if (normalized === "agent") {
    return (
      <Chip size="sm" variant="flat" color="secondary" startContent={<Bot className="h-3 w-3" />}>
        AI Agent
      </Chip>
    );
  }
  if (normalized === "user") {
    return (
      <Chip size="sm" variant="flat" color="primary" startContent={<UserCheck className="h-3 w-3" />}>
        Operator
      </Chip>
    );
  }
  if (normalized === "customer") {
    return (
      <Chip size="sm" variant="flat" color="success" startContent={<User className="h-3 w-3" />}>
        Customer
      </Chip>
    );
  }
  return (
    <Chip size="sm" variant="flat" color="default" startContent={<Cpu className="h-3 w-3" />}>
      System
    </Chip>
  );
}

export function TimelineList({ entries }: { entries: TimelineEntry[] }) {
  if (entries.length === 0) {
    return <p className="text-xs text-slate-500">No workflow or audit events recorded yet.</p>;
  }

  return (
    <ol className="relative space-y-4 border-l border-slate-200 pl-5">
      {entries.map((entry, idx) => (
        <li key={`${entry.occurred_at}-${idx}`} className="relative">
          <span className="absolute -left-[25px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-white bg-[#0F4C81]" />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-medium text-slate-900">
                {humanizeSnakeCase(entry.title)}
              </span>
              <ActorBadge actorType={entry.actor_type} />
              <span className="text-[11px] uppercase tracking-wider text-slate-400">
                {entry.entry_type}
              </span>
            </div>
            <time className="font-mono text-[11px] text-slate-500">
              {formatDateTime(entry.occurred_at)}
            </time>
          </div>
          {(entry.from_state || entry.to_state) && (
            <p className="mt-1 text-xs text-slate-600">
              State:{" "}
              <span className="font-mono text-slate-700">
                {entry.from_state ?? "start"} &rarr; {entry.to_state ?? "same"}
              </span>
            </p>
          )}
          {Object.keys(entry.details ?? {}).length > 0 && (
            <pre className="mt-1.5 overflow-x-auto rounded-md bg-slate-50 px-2.5 py-1.5 font-mono text-[11px] text-slate-600 border border-slate-200/70">
              {JSON.stringify(entry.details, null, 2)}
            </pre>
          )}
        </li>
      ))}
    </ol>
  );
}
