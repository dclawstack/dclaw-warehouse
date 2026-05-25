"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Building2,
  CheckCircle2,
  Headphones,
  Languages,
  Mic,
  Play,
  Square,
  XCircle,
} from "lucide-react";
import {
  picking,
  voice,
  type PickList,
  type VoiceInstruction,
  type VoiceSession,
  type VoiceTurn,
} from "@/lib/api";

const LANGUAGES = ["en", "es", "fr", "de"] as const;

export default function VoicePage() {
  const [picklists, setPicklists] = useState<PickList[]>([]);
  const [pickerCode, setPickerCode] = useState("W-1");
  const [picklistId, setPicklistId] = useState<string>("");
  const [language, setLanguage] = useState<(typeof LANGUAGES)[number]>("en");
  const [session, setSession] = useState<VoiceSession | null>(null);
  const [instruction, setInstruction] = useState<VoiceInstruction | null>(null);
  const [transcript, setTranscript] = useState("");
  const [turns, setTurns] = useState<VoiceTurn[]>([]);
  const [error, setError] = useState<string | null>(null);
  const transcriptRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    void (async () => {
      try {
        setPicklists(await picking.list());
      } catch {
        /* ignore */
      }
    })();
  }, []);

  async function refreshTurns(id: string) {
    try {
      setTurns(await voice.turns(id));
    } catch {
      /* ignore */
    }
  }

  async function handleStart() {
    setError(null);
    if (!picklistId) return;
    try {
      const s = await voice.start({
        worker_code: pickerCode,
        picklist_id: picklistId,
        language,
      });
      setSession(s);
      const nxt = await voice.next(s.id);
      setInstruction(nxt);
      setTurns([]);
      transcriptRef.current?.focus();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to start session");
    }
  }

  async function handleRespond() {
    if (!session || !transcript.trim()) return;
    setError(null);
    try {
      const r = await voice.respond(session.id, transcript);
      setTranscript("");
      setInstruction(r.next);
      await refreshTurns(session.id);
      if (r.next === null) {
        const fresh = await voice.listSessions(pickerCode);
        setSession(fresh.find((s) => s.id === session.id) ?? session);
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Respond failed");
    }
  }

  async function handleEnd() {
    if (!session) return;
    try {
      await voice.end(session.id);
      setInstruction(null);
      const fresh = await voice.listSessions(pickerCode);
      setSession(fresh.find((s) => s.id === session.id) ?? session);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "End failed");
    }
  }

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white px-6 py-4 flex items-center gap-3">
        <Building2 className="h-6 w-6 text-indigo-600" />
        <h1 className="text-xl font-bold text-indigo-600">DClaw Warehouse</h1>
      </header>

      <section className="mx-auto max-w-5xl px-6 py-8">
        <div className="mb-6 flex items-center gap-3">
          <Headphones className="h-6 w-6 text-indigo-600" />
          <h2 className="text-2xl font-semibold">Voice picking</h2>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}

        {!session || session.status !== "active" ? (
          <div className="rounded-xl border bg-white p-6 shadow-sm">
            <h3 className="mb-4 text-sm font-semibold">Start a voice session</h3>
            <div className="grid gap-4 sm:grid-cols-[1fr_2fr_auto_auto]">
              <input
                value={pickerCode}
                onChange={(e) => setPickerCode(e.target.value)}
                placeholder="Worker code"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <select
                value={picklistId}
                onChange={(e) => setPicklistId(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Select picklist…</option>
                {picklists.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.reference} ({p.lines.length} lines · {p.status})
                  </option>
                ))}
              </select>
              <div className="flex items-center gap-1 rounded-lg border border-slate-300 px-2 py-1 text-sm">
                <Languages className="h-4 w-4 text-slate-400" />
                <select
                  value={language}
                  onChange={(e) => setLanguage(e.target.value as (typeof LANGUAGES)[number])}
                  className="border-none bg-transparent text-sm outline-none"
                >
                  {LANGUAGES.map((l) => (
                    <option key={l} value={l}>
                      {l.toUpperCase()}
                    </option>
                  ))}
                </select>
              </div>
              <button
                type="button"
                onClick={handleStart}
                disabled={!picklistId}
                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-40"
              >
                <Play className="h-4 w-4" /> Start
              </button>
            </div>
          </div>
        ) : (
          <div className="grid gap-6 lg:grid-cols-[3fr_2fr]">
            <div className="rounded-xl border bg-white p-6 shadow-sm">
              <div className="mb-4 flex items-center justify-between text-xs text-slate-500">
                <span>session {session.id.slice(0, 8)}… · {language.toUpperCase()}</span>
                <button
                  type="button"
                  onClick={handleEnd}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2 py-1 text-xs font-semibold hover:bg-slate-50"
                >
                  <Square className="h-3 w-3" /> End session
                </button>
              </div>

              {instruction ? (
                <>
                  <div className="mb-6 rounded-2xl bg-indigo-600 px-6 py-5 text-lg font-medium text-white shadow">
                    {instruction.instruction_text}
                  </div>
                  <div className="mb-4 text-xs uppercase tracking-wide text-slate-500">
                    Expected qty {instruction.expected_quantity}
                    {instruction.expected_check_digit && (
                      <span className="ml-2">· check digit {instruction.expected_check_digit}</span>
                    )}
                  </div>

                  <div className="flex gap-2">
                    <input
                      ref={transcriptRef}
                      value={transcript}
                      onChange={(e) => setTranscript(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") void handleRespond();
                      }}
                      placeholder='e.g. "two confirm 01"'
                      className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                    <button
                      type="button"
                      onClick={handleRespond}
                      disabled={!transcript.trim()}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-40"
                    >
                      <Mic className="h-4 w-4" /> Submit
                    </button>
                  </div>
                </>
              ) : (
                <p className="text-sm text-slate-500">All stops complete — session ended.</p>
              )}
            </div>

            <div className="rounded-xl border bg-white p-5 shadow-sm">
              <h3 className="mb-3 text-sm font-semibold">Turn history</h3>
              {turns.length === 0 ? (
                <p className="text-sm text-slate-500">No turns yet.</p>
              ) : (
                <ul className="space-y-3 text-sm">
                  {turns.slice().reverse().map((t) => (
                    <li key={t.id} className="rounded-lg border border-slate-200 p-3">
                      <div className="flex items-center justify-between text-xs text-slate-500">
                        <span className="font-mono">{t.parsed_command ?? "—"}</span>
                        {t.accepted ? (
                          <span className="inline-flex items-center gap-1 text-emerald-700">
                            <CheckCircle2 className="h-3 w-3" /> accepted
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-red-700">
                            <XCircle className="h-3 w-3" /> rejected
                          </span>
                        )}
                      </div>
                      <div className="mt-1 italic text-slate-700">"{t.picker_said}"</div>
                      {t.rejection_reason && (
                        <div className="mt-1 text-xs text-red-600">{t.rejection_reason}</div>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </section>
    </main>
  );
}
