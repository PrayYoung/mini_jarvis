"use client";

import ReactMarkdown from "react-markdown";
import type { Citation } from "@/lib/api";
import CitationChips from "./CitationChips";

export type ChatMessageProps = {
  role: "user" | "agent";
  content: string;
  citations?: Citation[];
  confidence?: number;
};

export default function ChatMessage({ role, content, citations = [], confidence }: ChatMessageProps) {
  const isUser = role === "user";
  return (
    <div className={`flex flex-col gap-2 rounded-lg border border-slate-800 bg-slate-900/60 p-4 ${isUser ? "items-end" : "items-start"}`}>
      <div className="text-xs uppercase tracking-wide text-slate-400">{isUser ? "You" : "Mini Jarvis"}</div>
      <div className="max-w-none text-sm leading-relaxed text-slate-100">
        <ReactMarkdown>{content}</ReactMarkdown>
      </div>
      {!isUser && (
        <div className="flex w-full flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
          <CitationChips citations={citations} />
          {typeof confidence === "number" && <span>Confidence: {(confidence * 100).toFixed(0)}%</span>}
        </div>
      )}
    </div>
  );
}
