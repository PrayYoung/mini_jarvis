const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8080";

export type Citation = {
  title: string;
  url: string;
  chunkIndex: number;
};

export type AskResponse = {
  answer: string;
  citations: Citation[];
  confidence: number;
};

export async function askQuestion(query: string): Promise<AskResponse> {
  const response = await fetch(`${API_BASE}/v1/ask`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    credentials: "include",
    body: JSON.stringify({ query }),
  });

  if (!response.ok) {
    throw new Error(`API request failed (${response.status})`);
  }

  return response.json();
}

export async function triggerResync(): Promise<void> {
  const response = await fetch(`${API_BASE}/v1/resync`, {
    method: "POST",
    credentials: "include",
  });
  if (!response.ok) {
    throw new Error(`Resync failed (${response.status})`);
  }
}

export type SettingsData = {
  allowedSpaces: string[];
  excludeLabels: string[];
  allowSensitive: boolean;
};

export async function fetchSettings(): Promise<SettingsData> {
  const response = await fetch(`${API_BASE}/v1/settings`, {
    credentials: "include",
  });
  if (!response.ok) {
    throw new Error(`Settings fetch failed (${response.status})`);
  }
  return response.json();
}

export type AuditLogEntry = {
  timestamp: string;
  queryHash: string;
  topCitations: Citation[];
};

export async function fetchAuditLog(): Promise<AuditLogEntry[]> {
  const response = await fetch(`${API_BASE}/v1/audit`, {
    credentials: "include",
  });
  if (!response.ok) {
    throw new Error(`Audit log fetch failed (${response.status})`);
  }
  return response.json();
}
