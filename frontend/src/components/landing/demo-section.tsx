"use client";

import React, { useEffect, useState } from "react";
import {
  Database,
  Github,
  Play,
  RefreshCw,
  Terminal,
  Trash2,
} from "lucide-react";
import { auth, demo, tokenStore, type DemoStatus } from "@/lib/api";

type Phase = "loading" | "ready" | "unavailable";

export function DemoSection() {
  const [status, setStatus] = useState<DemoStatus | null>(null);
  const [phase, setPhase] = useState<Phase>("loading");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      const s = await demo.status();
      setStatus(s);
      setPhase(s.enabled ? "ready" : "unavailable");
    } catch {
      // Backend unreachable (e.g. landing served alone on Vercel, no API).
      setStatus(null);
      setPhase("unavailable");
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function handleSeed() {
    setBusy(true);
    setError(null);
    try {
      const s = await demo.seed();
      setStatus(s);
      // Auto-log-in as the demo user the seed just created.
      if (s.credentials) {
        const r = await auth.login(s.credentials.email, s.credentials.password);
        tokenStore.set(r.access_token);
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Seed failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleReset() {
    setBusy(true);
    setError(null);
    try {
      const s = await demo.reset();
      setStatus(s);
      tokenStore.clear();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Reset failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="border-y border-indigo-100 bg-indigo-50/40">
      <div className="mx-auto max-w-5xl px-6 py-16">
        <div className="grid items-center gap-8 lg:grid-cols-[1fr_auto]">
          <div>
            <div className="inline-flex items-center gap-1 rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-indigo-700">
              <Database className="h-3 w-3" /> Try the demo
            </div>
            <h2 className="mt-3 text-3xl font-bold text-slate-900">
              Spin up a sample warehouse in one click.
            </h2>
            <p className="mt-3 max-w-2xl text-slate-600">
              The demo seeds a complete dataset — warehouse, zones, bins, SKUs,
              inventory, an open ASN with putaway tasks, three orders in mixed
              states, a picklist with an optimized route, workers, robots,
              carton types, and a dock appointment. Everything is prefixed{" "}
              <code className="rounded bg-white px-1.5 py-0.5 font-mono text-xs text-indigo-700">
                DEMO-
              </code>{" "}
              so Reset cleans up only what was seeded.
            </p>

            {phase === "ready" && status?.seeded && (
              <>
                <p className="mt-3 text-sm text-slate-700">
                  <strong>Seeded:</strong>{" "}
                  {Object.entries(status.counts)
                    .map(([k, v]) => `${v} ${k}`)
                    .join(" · ")}
                </p>
                {status.credentials && (
                  <p className="mt-2 text-xs text-slate-600">
                    Signed in as{" "}
                    <code className="rounded bg-white px-1.5 py-0.5 font-mono text-indigo-700">
                      {status.credentials.email}
                    </code>{" "}
                    / password{" "}
                    <code className="rounded bg-white px-1.5 py-0.5 font-mono text-indigo-700">
                      {status.credentials.password}
                    </code>
                  </p>
                )}
              </>
            )}

            {phase === "unavailable" && (
              <div className="mt-5 rounded-xl border border-slate-200 bg-white p-4">
                <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-800">
                  <Terminal className="h-4 w-4 text-indigo-600" />
                  Backend not connected to this deploy
                </div>
                <p className="text-sm text-slate-600">
                  This is the marketing build — there&rsquo;s no live API behind it.
                  To run the seed-and-explore flow against a real database,
                  clone the repo and bring up the full stack:
                </p>
                <pre className="mt-3 overflow-x-auto rounded-lg bg-slate-900 px-3 py-2 text-xs leading-relaxed text-slate-100">
                  <code>
{`git clone https://github.com/dclawstack/dclaw-warehouse
cd dclaw-warehouse
docker compose up   # frontend on :3042, API on :18112`}
                  </code>
                </pre>
                <p className="mt-3 text-xs text-slate-500">
                  The docker-compose file sets{" "}
                  <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">
                    ENABLE_DEMO_MODE=true
                  </code>{" "}
                  so this section will activate locally. Production deploys
                  leave it off — the demo endpoints return 403.
                </p>
              </div>
            )}

            {error && (
              <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
                {error}
              </div>
            )}
          </div>

          <div className="flex flex-col gap-2 sm:flex-row lg:flex-col">
            {phase === "loading" && (
              <div className="text-xs text-slate-400">Checking demo backend…</div>
            )}

            {phase === "ready" && !status?.seeded && (
              <button
                type="button"
                onClick={handleSeed}
                disabled={busy}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow hover:bg-indigo-700 disabled:opacity-50"
              >
                <Play className="h-4 w-4" />
                {busy ? "Seeding…" : "Seed demo data"}
              </button>
            )}

            {phase === "ready" && status?.seeded && (
              <>
                <a
                  href="/dashboard"
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow hover:bg-indigo-700"
                >
                  Open the dashboard →
                </a>
                <button
                  type="button"
                  onClick={handleSeed}
                  disabled={busy}
                  className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  <RefreshCw className="h-4 w-4" />
                  {busy ? "Re-seeding…" : "Re-seed"}
                </button>
                <button
                  type="button"
                  onClick={handleReset}
                  disabled={busy}
                  className="inline-flex items-center justify-center gap-2 rounded-lg border border-red-200 bg-white px-5 py-3 text-sm font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"
                >
                  <Trash2 className="h-4 w-4" />
                  Clear demo data
                </button>
              </>
            )}

            {phase === "unavailable" && (
              <a
                href="https://github.com/dclawstack/dclaw-warehouse"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow hover:bg-indigo-700"
              >
                <Github className="h-4 w-4" /> Clone the repo
              </a>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
