"use client";

import React, { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { Bot, Send, X, Sparkles } from "lucide-react";
import { copilot, type CopilotSuggestion } from "@/lib/api";

const HIDE_ON = ["/", "/login"];

interface Turn {
  role: "user" | "assistant";
  content: string;
  suggestions?: CopilotSuggestion[];
  provider?: string;
}

export function FloatingCopilot() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [turns, pending]);

  if (HIDE_ON.includes(pathname)) return null;

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const message = draft.trim();
    if (!message || pending) return;
    setDraft("");
    setError(null);
    setTurns((t) => [...t, { role: "user", content: message }]);
    setPending(true);
    try {
      const r = await copilot.chat(message);
      setTurns((t) => [
        ...t,
        {
          role: "assistant",
          content: r.answer,
          suggestions: r.suggestions,
          provider: r.provider,
        },
      ]);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Copilot request failed");
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      {!open && (
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-label="Open Warehouse Copilot"
          className="fixed bottom-6 right-6 z-40 inline-flex items-center gap-2 rounded-full bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-lg hover:bg-indigo-700"
        >
          <Sparkles className="h-4 w-4" />
          Ask Copilot
        </button>
      )}

      {open && (
        <div className="fixed bottom-6 right-6 z-40 flex h-[32rem] w-[26rem] max-w-[calc(100vw-3rem)] flex-col rounded-2xl border bg-white shadow-2xl">
          <header className="flex items-center justify-between border-b px-4 py-3">
            <div className="flex items-center gap-2">
              <Bot className="h-5 w-5 text-indigo-600" />
              <span className="text-sm font-semibold">Warehouse Copilot</span>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close Copilot"
              className="rounded p-1 text-slate-500 hover:bg-slate-100"
            >
              <X className="h-4 w-4" />
            </button>
          </header>

          <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto px-4 py-3">
            {turns.length === 0 && (
              <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
                Ask about open orders, low stock, picking bottlenecks, or what to do next.
              </div>
            )}
            {turns.map((t, i) => (
              <div
                key={i}
                className={
                  t.role === "user"
                    ? "ml-8 rounded-2xl rounded-br-sm bg-indigo-600 px-3 py-2 text-sm text-white"
                    : "mr-8 rounded-2xl rounded-bl-sm border bg-white px-3 py-2 text-sm text-slate-800"
                }
              >
                <p className="whitespace-pre-wrap">{t.content}</p>
                {t.suggestions && t.suggestions.length > 0 && (
                  <div className="mt-3 space-y-1.5">
                    {t.suggestions.map((s, j) => (
                      <div key={j} className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1.5">
                        <div className="text-xs font-semibold text-slate-900">{s.title}</div>
                        {s.rationale && (
                          <div className="text-[11px] text-slate-600">{s.rationale}</div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
                {t.provider && t.role === "assistant" && (
                  <div className="mt-2 text-[10px] uppercase tracking-wide text-slate-400">
                    via {t.provider}
                  </div>
                )}
              </div>
            ))}
            {pending && (
              <div className="mr-8 rounded-2xl rounded-bl-sm border bg-white px-3 py-2 text-sm text-slate-500">
                Thinking…
              </div>
            )}
            {error && (
              <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800">
                {error}
              </div>
            )}
          </div>

          <form onSubmit={send} className="flex gap-2 border-t px-3 py-3">
            <input
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="Ask anything about the warehouse…"
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
              disabled={pending}
            />
            <button
              type="submit"
              disabled={pending || !draft.trim()}
              className="inline-flex items-center justify-center rounded-lg bg-indigo-600 px-3 text-white disabled:opacity-40 hover:bg-indigo-700"
              aria-label="Send"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </div>
      )}
    </>
  );
}
