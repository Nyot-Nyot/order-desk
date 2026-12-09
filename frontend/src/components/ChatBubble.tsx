"use client";

import React from "react";
import { Chip } from "@heroui/react";
import { Bot, Check, CheckCheck, AlertCircle, User, UserCheck, Info } from "lucide-react";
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
    return `Voice note: ${transcript}`;
  }
  const media = message.content?.media as { transcription_status?: unknown } | undefined;
  const status = typeof media?.transcription_status === "string" ? media.transcription_status : "";
  if (status === "failed") {
    return "Voice note (transcription failed)";
  }
  if (status === "unavailable") {
    return "Voice note (transcription unavailable)";
  }
  return `[${message.message_type}] ${JSON.stringify(message.content)}`;
}

export function ChatBubble({ message }: { message: ConversationMessage }) {
  const sender = message.sender_type.toLowerCase();
  const text = extractMessageText(message);

  if (sender === "system") {
    return (
      <div className="flex justify-center py-1">
        <div className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-[11px] text-slate-600">
          <Info className="h-3.5 w-3.5 text-slate-500" />
          <span>{text}</span>
          <span className="text-slate-400">&middot; {formatDateTime(message.received_at)}</span>
        </div>
      </div>
    );
  }

  const isInbound = message.direction === "inbound" || sender === "customer";
  const isOperator = sender === "operator";

  return (
    <div className={`flex flex-col ${isInbound ? "items-start" : "items-end"}`}>
      <div className="mb-1 flex items-center gap-1.5 text-[11px] text-slate-500">
        {isInbound ? (
          <Chip size="sm" variant="flat" color="default" startContent={<User className="h-3 w-3" />}>
            Customer
          </Chip>
        ) : isOperator ? (
          <Chip
            size="sm"
            variant="flat"
            color="primary"
            startContent={<UserCheck className="h-3 w-3" />}
          >
            Human Operator
          </Chip>
        ) : (
          <Chip
            size="sm"
            variant="flat"
            color="secondary"
            startContent={<Bot className="h-3 w-3" />}
          >
            AI Agent
          </Chip>
        )}
        <span>{formatDateTime(message.received_at)}</span>
      </div>

      <div
        className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap shadow-sm ${
          isInbound
            ? "rounded-tl-sm border border-divider bg-content1 text-foreground"
            : isOperator
              ? "rounded-tr-sm bg-primary text-primary-foreground"
              : "rounded-tr-sm border border-primary-200 bg-primary-50 text-foreground"
        }`}
      >
        {text}
      </div>

      {!isInbound && (
        <div className="mt-1 flex items-center gap-1 text-[11px] text-slate-400">
          {message.delivery_status === "failed" ? (
            <span className="inline-flex items-center gap-1 text-red-600">
              <AlertCircle className="h-3 w-3" />
              Failed{message.error_message ? `: ${message.error_message}` : ""}
            </span>
          ) : message.delivery_status === "read" || message.delivery_status === "delivered" ? (
            <span className="inline-flex items-center gap-1 text-emerald-600">
              <CheckCheck className="h-3 w-3" />
              {message.delivery_status}
            </span>
          ) : (
            <span className="inline-flex items-center gap-1">
              <Check className="h-3 w-3" />
              {message.delivery_status}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
