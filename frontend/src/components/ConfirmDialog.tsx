"use client";

import React from "react";
import { Modal, ModalBody, ModalContent, ModalFooter, ModalHeader } from "@heroui/react";

export function ConfirmDialog({
  isOpen,
  onClose,
  onConfirm,
  title,
  description,
  confirmLabel = "Ya",
  confirmColor = "danger",
  isLoading = false,
}: {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void | Promise<void>;
  title: string;
  description: string;
  confirmLabel?: string;
  confirmColor?: "primary" | "danger" | "warning" | "success";
  isLoading?: boolean;
}) {
  const confirmBg = confirmColor === "danger" ? "border-danger" : "border-primary";

  return (
    <Modal isOpen={isOpen} onClose={onClose} size="md">
      <ModalContent className="rounded-lg border border-divider bg-content1 shadow-lg">
        <ModalHeader className="border-b border-divider px-4 py-3">
          <h2 className="text-base font-semibold text-foreground">{title}</h2>
        </ModalHeader>
        <ModalBody className="px-4 py-3">
          <p className="text-sm text-default-600">{description}</p>
        </ModalBody>
        <ModalFooter className="border-t border-divider px-4 py-3 flex justify-end gap-2">
          <button
            type="button"
            className="focus-ring inline-flex items-center justify-center rounded-md border border-divider bg-content1 px-3 py-2 text-xs font-medium text-default-600 hover:bg-default-50 transition-colors"
            onClick={onClose}
            disabled={isLoading}
          >
            Batal
          </button>
          <button
            type="button"
            className={`focus-ring inline-flex items-center justify-center rounded-md border ${confirmBg} bg-${confirmColor}-50 px-3 py-2 text-xs font-medium text-${confirmColor}-700 hover:bg-${confirmColor}-100 transition-colors`}
            onClick={onConfirm}
            disabled={isLoading}
          >
            {isLoading ? "Memproses…" : confirmLabel}
          </button>
        </ModalFooter>
      </ModalContent>
    </Modal>
  );
}
