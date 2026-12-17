"use client";

import React from "react";
import { AlertCircle, Inbox, RefreshCw } from "lucide-react";

export function LoadingState({ message = "Memuat data…" }: { message?: string }) {
  return (
    <div className="rounded-md border border-divider bg-content1" role="status" aria-label={message}>
      <div className="flex flex-col items-center justify-center gap-3 py-14 px-4">
        <div className="flex h-8 w-8 items-center justify-center rounded-full border-2 border-divider border-t-primary animate-spin" />
        <p className="text-sm text-default-500">{message}</p>
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
  icon?: React.ReactNode;
}) {
  return (
    <div className="rounded-md border border-dashed border-divider bg-content1/50" role="region" aria-label={title}>
      <div className="flex flex-col items-center justify-center gap-2.5 py-12 px-4 text-center">
        <div className="flex h-11 w-11 items-center justify-center rounded-md bg-default-100 text-default-500">
          {icon ?? <Inbox className="h-5 w-5" />}
        </div>
        <h3 className="text-sm font-semibold text-foreground">{title}</h3>
        <p className="max-w-md text-xs text-default-500">{description}</p>
        {action && <div className="pt-2">{action}</div>}
      </div>
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="rounded-md border border-divider bg-content1" role="alert" aria-label={message}>
      <div className="flex flex-row items-center justify-between gap-4 p-4">
        <div className="flex items-start gap-3">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-default-500" />
          <div>
            <p className="text-sm font-semibold text-foreground">Tidak dapat memuat tampilan</p>
            <p className="text-xs text-default-500">{message}</p>
          </div>
        </div>
        {onRetry && (
          <button
            type="button"
            className="focus-ring inline-flex items-center gap-2 rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-primary hover:bg-default-50 transition-colors"
            onClick={onRetry}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Muat Ulang
          </button>
        )}
      </div>
    </div>
  );
}
