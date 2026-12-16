"use client";

import React from "react";
import { Button, Card, CardBody, Spinner } from "@heroui/react";
import { AlertCircle, Inbox, RefreshCw } from "lucide-react";

export function LoadingState({ message = "Memuat data…" }: { message?: string }) {
  return (
    <Card shadow="sm" className="border border-divider bg-content1">
      <CardBody className="flex flex-col items-center justify-center gap-3 py-14">
        <Spinner size="md" color="primary" />
        <p className="text-sm text-default-500">{message}</p>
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
    <Card shadow="none" className="border border-dashed border-divider bg-content1/80">
      <CardBody className="flex flex-col items-center justify-center gap-2.5 py-12 text-center">
        <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-default-100 text-default-500">
          {icon ?? <Inbox className="h-5 w-5" />}
        </div>
        <h3 className="text-sm font-semibold text-foreground">{title}</h3>
        <p className="max-w-md text-xs text-default-500">{description}</p>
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
    <Card shadow="sm" className="border border-danger-200 bg-danger-50/70">
      <CardBody className="flex flex-row items-center justify-between gap-4 p-4">
        <div className="flex items-start gap-3">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-danger" />
          <div>
            <p className="text-sm font-semibold text-danger-800">Tidak dapat memuat tampilan</p>
            <p className="text-xs text-danger-700">{message}</p>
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
            Muat Ulang
          </Button>
        )}
      </CardBody>
    </Card>
  );
}
