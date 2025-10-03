"use client";

import type { Citation } from "@/lib/api";

type Props = {
  citations: Citation[];
};

export default function CitationChips({ citations }: Props) {
  if (!citations?.length) return null;

  return (
    <div className="flex flex-wrap gap-2">
      {citations.map((citation, idx) => (
        <a
          key={`${citation.url}-${citation.chunkIndex}-${idx}`}
          href={citation.url}
          target="_blank"
          rel="noreferrer"
          className="rounded-full border border-slate-700 bg-slate-800 px-3 py-1 text-xs text-slate-100 hover:border-slate-500"
        >
          [{idx + 1}] {citation.title}
        </a>
      ))}
    </div>
  );
}
