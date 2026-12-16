"use client";

import React from "react";
import { Button, Card, CardBody, Spinner } from "@heroui/react";
import { AlertCircle, Inbox, RefreshCw } from "lucide-react";

export function LoadingState({ message = "Loading data…" }: { message?: string }) {
  return (
    <Card className="border border-slate-200 shadow-none">
      <CardBody className="flex flex-col items-center justify-center gap-3 py-12">
        <Spinner size="md" color="primary" />
        <p className="text-sm text-slate-500">{message}</p>
      </CardBody>
    </Card>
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
    <Card className="border border-dashed border-slate-300 bg-white/70 shadow-none">
      <CardBody className="flex flex-col items-center justify-center gap-2 py-12 text-center">
        <div className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-500">
          {icon ?? <Inbox className="h-5 w-5" />}
        </div>
        <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
        <p className="max-w-md text-xs text-slate-500">{description}</p>
        {action && <div className="pt-2">{action}</div>}
      </CardBody>
    </Card>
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
    <Card className="border border-red-200 bg-red-50/70 shadow-none">
      <CardBody className="flex flex-row items-center justify-between gap-4 p-4">
        <div className="flex items-start gap-3">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-600" />
          <div>
            <p className="text-sm font-semibold text-red-900">Unable to load view</p>
            <p className="text-xs text-red-700">{message}</p>
          </div>
        </div>
        {onRetry && (
          <Button
            size="sm"
            variant="flat"
            color="danger"
            startContent={<RefreshCw className="h-3.5 w-3.5" />}
            onPress={onRetry}
          >
            Retry
          </Button>
        )}
      </CardBody>
    </Card>
  );
}
