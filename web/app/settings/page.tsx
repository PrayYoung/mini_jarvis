"use client";

import { useEffect, useState } from "react";
import { fetchAuditLog, fetchSettings, triggerResync, type AuditLogEntry } from "@/lib/api";

export default function SettingsPage() {
  const [allowedSpaces, setAllowedSpaces] = useState<string[]>([]);
  const [excludeLabels, setExcludeLabels] = useState<string[]>([]);
  const [allowSensitive, setAllowSensitive] = useState(false);
  const [audit, setAudit] = useState<AuditLogEntry[]>([]);
  const [token, setToken] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const settings = await fetchSettings();
        setAllowedSpaces(settings.allowedSpaces);
        setExcludeLabels(settings.excludeLabels);
        setAllowSensitive(settings.allowSensitive);
        const log = await fetchAuditLog();
        setAudit(log);
      } catch (err) {
        console.error(err);
        setError("Unable to load settings");
      }
    }
    load();
  }, []);

  async function handleResync() {
    setError(null);
    setSuccess(null);
    try {
      await triggerResync();
      setSuccess("Sync triggered");
    } catch (err) {
      console.error(err);
      setError("Failed to start sync");
    }
  }

  function downloadAuditLog() {
    const csv = ["timestamp,queryHash,citations"].concat(
      audit.map((entry) => {
        const citations = entry.topCitations.map((c) => `${c.title} (${c.url})`).join(";");
        return `${entry.timestamp},${entry.queryHash},"${citations}"`;
      })
    );
    const blob = new Blob([csv.join("\n")], { type: "text/csv" });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "mini_jarvis-audit-log.csv";
    link.click();
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-3xl flex-col gap-6 px-4 py-10">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-100">Settings</h1>
        <a href="/chat" className="text-sm text-slate-400 hover:text-slate-200">
          Back to chat
        </a>
      </header>

      {error && <div className="rounded bg-red-900/40 px-4 py-2 text-sm text-red-200">{error}</div>}
      {success && <div className="rounded bg-emerald-900/40 px-4 py-2 text-sm text-emerald-200">{success}</div>}

      <section className="rounded-lg border border-slate-800 bg-slate-900/50 p-6">
        <h2 className="mb-2 text-lg font-semibold text-slate-100">Access</h2>
        <p className="text-sm text-slate-400">Enter the shared access token to unlock the UI. Token stays in an HTTP-only cookie.</p>
        <form
          onSubmit={async (event) => {
            event.preventDefault();
            setError(null);
            setSuccess(null);
            try {
              const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8080"}/v1/session`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ token }),
                credentials: "include",
              });
              if (!response.ok) {
                throw new Error("Invalid token");
              }
              setToken("");
              setSuccess("Session established");
            } catch (err) {
              console.error(err);
              setError("Failed to create session");
            }
          }}
          className="mt-4 flex flex-col gap-3"
        >
          <input
            type="password"
            value={token}
            onChange={(event) => setToken(event.target.value)}
            placeholder="Bearer access token"
            className="rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-slate-100 focus:border-slate-600 focus:outline-none"
          />
          <button type="submit" className="self-start rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-500">
            Start session
          </button>
        </form>
      </section>

      <section className="rounded-lg border border-slate-800 bg-slate-900/50 p-6">
        <h2 className="mb-2 text-lg font-semibold text-slate-100">Confluence scope</h2>
        <p className="text-sm text-slate-400">Mini Jarvis only syncs the spaces and pages listed below.</p>
        <div className="mt-4 flex flex-wrap gap-2 text-sm text-slate-200">
          {allowedSpaces.length ? allowedSpaces.map((space) => <span key={space} className="rounded-full border border-slate-700 px-3 py-1">{space}</span>) : <span>No spaces configured.</span>}
        </div>
        <div className="mt-4 text-sm text-slate-400">
          <strong>Exclude labels:</strong> {excludeLabels.join(", ") || "(none)"}
        </div>
        <div className="mt-4 text-sm text-slate-400">
          <strong>ALLOW_SENSITIVE:</strong> {allowSensitive ? "true" : "false"}
        </div>
      </section>

      <section className="rounded-lg border border-slate-800 bg-slate-900/50 p-6">
        <h2 className="mb-2 text-lg font-semibold text-slate-100">Synchronization</h2>
        <p className="text-sm text-slate-400">Trigger a manual sync. Runs in the background via FastAPI.</p>
        <button
          onClick={handleResync}
          className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-500"
        >
          Resync now
        </button>
      </section>

      <section className="rounded-lg border border-slate-800 bg-slate-900/50 p-6">
        <h2 className="mb-2 text-lg font-semibold text-slate-100">Audit log</h2>
        <p className="text-sm text-slate-400">Recent questions are recorded with citations. Export for compliance.</p>
        <button
          onClick={downloadAuditLog}
          className="mt-4 rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200 hover:border-slate-500"
        >
          Export CSV
        </button>
        <ul className="mt-4 flex flex-col gap-2 text-sm text-slate-300">
          {audit.map((entry) => (
            <li key={entry.timestamp} className="rounded border border-slate-800 bg-slate-900/60 p-3">
              <div className="text-xs uppercase text-slate-500">{entry.timestamp}</div>
              <div className="text-xs text-slate-500">Hash: {entry.queryHash}</div>
              <ul className="mt-2 flex flex-wrap gap-2 text-xs">
                {entry.topCitations.map((citation, idx) => (
                  <li key={`${entry.timestamp}-${idx}`} className="rounded border border-slate-700 px-2 py-1">
                    [{idx + 1}] {citation.title}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
