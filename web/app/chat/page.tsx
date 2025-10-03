"use client";

import { useState } from "react";
import ChatMessage from "@/components/ChatMessage";
import type { Citation } from "@/lib/api";
import { askQuestion } from "@/lib/api";


type Message = {
  role: "user" | "agent";
  content: string;
  citations?: Citation[];
  confidence?: number;
};

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [query, setQuery] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!query.trim()) return;

    setMessages((prev) => [...prev, { role: "user", content: query }]);
    setIsLoading(true);
    setError(null);

    try {
      const response = await askQuestion(query);
      setMessages((prev) => [
        ...prev,
        {
          role: "agent",
          content: response.answer,
          citations: response.citations,
          confidence: response.confidence,
        },
      ]);
    } catch (err) {
      console.error(err);
      setError("The agent could not answer your question. Please try again.");
    } finally {
      setIsLoading(false);
      setQuery("");
    }
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-3xl flex-col gap-4 px-4 py-10">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-100">Mini Jarvis Chat</h1>
        <nav className="text-sm text-slate-400">
          <a href="/settings" className="hover:text-slate-200">
            Settings
          </a>
        </nav>
      </header>

      <section className="flex flex-1 flex-col gap-4 overflow-y-auto">
        {messages.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-800 p-10 text-center text-slate-400">
            Ask a question about your Confluence spaces to get started.
          </div>
        ) : (
          messages.map((message, index) => <ChatMessage key={index} {...message} />)
        )}
      </section>

      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        {error && <div className="rounded bg-red-900/40 px-4 py-2 text-sm text-red-200">{error}</div>}
        <textarea
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search your knowledge base..."
          className="h-28 w-full rounded-lg border border-slate-800 bg-slate-900 p-3 text-slate-100 focus:border-slate-600 focus:outline-none"
        />
        <button
          type="submit"
          disabled={isLoading}
          className="rounded-lg bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-500 disabled:cursor-not-allowed disabled:bg-slate-700"
        >
          {isLoading ? "Thinking..." : "Ask"}
        </button>
      </form>
    </div>
  );
}
