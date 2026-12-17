"use client";

import React from "react";
import { AlertCircle, Bot, Check, CheckCheck, Info, User, UserCheck } from "lucide-react";
import { formatDateTime } from "@/lib/format";
import type { ConversationMessage } from "@/types/api";

function extractMessageText(message: ConversationMessage): string {
  const raw = message.content?.text;
  if (typeof raw === "string" && raw.trim().length > 0) {
    return raw;
  }
  const transcription = message.content?.transcription as { text?: unknown } | undefined;
  const transcript = typeof transcription?.text === "string" ? transcription.text.trim() : "";
  if (transcript) {
    return `Catatan suara: ${transcript}`;
  }
  const media = message.content?.media as { transcription_status?: unknown } | undefined;
  const status = typeof media?.transcription_status === "string" ? media.transcription_status : "";
  if (status === "failed") {
    return "Catatan suara (transkripsi gagal)";
  }
  if (status === "unavailable") {
    return "Catatan suara (transkripsi tidak tersedia)";
  }
  return `[${message.message_type}] ${JSON.stringify(message.content)}`;
}

export function ChatBubble({ message }: { message: ConversationMessage }) {
  const sender = message.sender_type.toLowerCase();
  const text = extractMessageText(message);

  if (sender === "system") {
    return (
      <div className="flex justify-center py-1">
        <div className="inline-flex items-center gap-1.5 rounded-sm border border-divider bg-default-100 px-3 py-1.5 text-[11px] text-default-500">
          <Info className="h-3.5 w-3.5 text-default-500" />
          <span>{text}</span>
          <span className="text-default-400">&middot; {formatDateTime(message.received_at)}</span>
        </div>
      </div>
    );
  }

  const isInbound = message.direction === "inbound" || sender === "customer";
  const isOperator = sender === "operator";

  return (
    <div className={`flex flex-col ${isInbound ? "items-start" : "items-end"}`}>
      <div className="mb-1 flex items-center gap-1.5 text-[11px] text-default-500">
        {isInbound ? (
          <span className="inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-0.5 text-[10px] font-semibold text-default-600">
            <User className="h-3 w-3" />
            Pelanggan
          </span>
        ) : isOperator ? (
          <span className="inline-flex items-center gap-1 rounded-sm border border-primary bg-primary-50 px-2 py-0.5 text-[10px] font-semibold text-primary-700">
            <UserCheck className="h-3 w-3" />
            Operator
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 rounded-sm border border-divider bg-content1 px-2 py-0.5 text-[10px] font-semibold text-default-600">
            <Bot className="h-3 w-3" />
            Asisten AI
          </span>
        )}
        <span>{formatDateTime(message.received_at)}</span>
      </div>

      <div
        className={`max-w-[80%] rounded-sm px-4 py-2.5 text-sm whitespace-pre-wrap shadow-sm ${
          isInbound
            ? "border border-divider bg-content1 text-foreground"
            : isOperator
              ? "bg-primary text-primary-foreground"
              : "border border-primary-200 bg-primary-50 text-foreground"
        }`}
      >
        {text}
      </div>

      {!isInbound && (
        <div className="mt-1 flex items-center gap-1 text-[11px] text-default-400">
          {message.delivery_status === "failed" ? (
            <span className="inline-flex items-center gap-1 text-danger-700">
              <AlertCircle className="h-3 w-3" />
              Gagal{message.error_message ? `: ${message.error_message}` : ""}
            </span>
          ) : message.delivery_status === "read" || message.delivery_status === "delivered" ? (
            <span className="inline-flex items-center gap-1 text-success-700">
              <CheckCheck className="h-3 w-3" />
              {message.delivery_status}
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-default-600">
              <Check className="h-3 w-3" />
              {message.delivery_status}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
