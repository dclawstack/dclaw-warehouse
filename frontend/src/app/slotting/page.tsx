"use client";

import React, { useEffect, useState } from "react";
import { ArrowRight, Building2, Layers, Sparkles, X } from "lucide-react";
import {
  slotting,
  warehouses,
  type ABCDistribution,
  type SlottingMove,
  type Warehouse,
} from "@/lib/api";

export default function SlottingPage() {
  const [warehouseList, setWarehouseList] = useState<Warehouse[]>([]);
  const [selectedWh, setSelectedWh] = useState<string>("");
  const [distribution, setDistribution] = useState<ABCDistribution | null>(null);
  const [moves, setMoves] = useState<SlottingMove[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  async function refresh() {
    try {
      const [dist, m] = await Promise.all([
        slotting.distribution(),
        slotting.listMoves(selectedWh ? { warehouse_id: selectedWh } : {}),
      ]);
      setDistribution(dist);
      setMoves(m);
      setError(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load");
    }
  }

  useEffect(() => {
    void (async () => {
      try {
        const w = await warehouses.list();
        setWarehouseList(w);
        if (w.length && !selectedWh) setSelectedWh(w[0].id);
      } catch {
        /* ignore */
      }
    })();
  }, []);

  useEffect(() => {
    void refresh();
  }, [selectedWh]);

  async function handleAnalyze() {
    setError(null);
    try {
      await slotting.analyze(30);
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Analyze failed");
    }
  }

  async function handleSuggest() {
    if (!selectedWh) return;
    setError(null);
    try {
      await slotting.suggest(selectedWh);
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Suggest failed");
    }
  }

  async function handleApply(id: string) {
    setBusyId(id);
    setError(null);
    try {
      await slotting.applyMove(id);
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Apply failed");
    } finally {
      setBusyId(null);
    }
  }

  async function handleDismiss(id: string) {
    setBusyId(id);
    setError(null);
    try {
      await slotting.dismissMove(id);
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Dismiss failed");
    } finally {
      setBusyId(null);
    }
  }

  const suggested = moves.filter((m) => m.status === "suggested");
  const applied = moves.filter((m) => m.status === "applied");
  const total = (distribution?.a_count ?? 0) + (distribution?.b_count ?? 0) +
    (distribution?.c_count ?? 0) + (distribution?.unclassified ?? 0);

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white px-6 py-4 flex items-center gap-3">
        <Building2 className="h-6 w-6 text-indigo-600" />
        <h1 className="text-xl font-bold text-indigo-600">DClaw Warehouse</h1>
      </header>

      <section className="mx-auto max-w-5xl px-6 py-8">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-2xl font-semibold">Slotting</h2>
          <div className="flex items-center gap-2">
            <select
              value={selectedWh}
              onChange={(e) => setSelectedWh(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Select warehouse…</option>
              {warehouseList.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.code} — {w.name}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={handleAnalyze}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold hover:bg-slate-50"
            >
              <Layers className="h-3 w-3" /> Re-classify (ABC)
            </button>
            <button
              type="button"
              onClick={handleSuggest}
              disabled={!selectedWh}
              className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-40"
            >
              <Sparkles className="h-3 w-3" /> Suggest moves
            </button>
          </div>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}

        {distribution && (
          <div className="mb-6 rounded-xl border bg-white p-5 shadow-sm">
            <div className="mb-3 flex items-baseline justify-between">
              <h3 className="text-sm font-semibold">ABC distribution</h3>
              <span className="text-xs text-slate-400">{total} SKUs total</span>
            </div>
            <div className="flex h-6 overflow-hidden rounded-full bg-slate-100">
              <Slice value={distribution.a_count} total={total} color="bg-emerald-500" label="A" />
              <Slice value={distribution.b_count} total={total} color="bg-indigo-500" label="B" />
              <Slice value={distribution.c_count} total={total} color="bg-amber-500" label="C" />
              <Slice value={distribution.unclassified} total={total} color="bg-slate-300" label="?" />
            </div>
            <div className="mt-3 grid grid-cols-4 gap-2 text-center text-xs">
              <Legend color="bg-emerald-500" label="A (fast)" count={distribution.a_count} />
              <Legend color="bg-indigo-500" label="B (mid)" count={distribution.b_count} />
              <Legend color="bg-amber-500" label="C (slow)" count={distribution.c_count} />
              <Legend color="bg-slate-300" label="Unclassified" count={distribution.unclassified} />
            </div>
          </div>
        )}

        <div className="rounded-xl border bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-baseline justify-between">
            <h3 className="text-sm font-semibold">Suggested moves</h3>
            <span className="text-xs text-slate-400">
              {suggested.length} open · {applied.length} applied
            </span>
          </div>
          {suggested.length === 0 ? (
            <p className="text-sm text-slate-500">
              {selectedWh
                ? "No open suggestions. Click 'Suggest moves' to recompute."
                : "Pick a warehouse above to view suggestions."}
            </p>
          ) : (
            <ul className="divide-y">
              {suggested.map((m) => (
                <li key={m.id} className="flex items-center gap-3 py-3">
                  <div className="flex h-8 w-8 items-center justify-center rounded-full bg-indigo-100 text-xs font-semibold text-indigo-700">
                    +{m.score}
                  </div>
                  <div className="flex-1">
                    <div className="text-sm font-semibold">
                      <span className="font-mono">{m.sku_id.slice(0, 8)}…</span>
                      <span className="text-slate-400 mx-2">·</span>
                      <span className="font-mono">{m.source_bin_id.slice(0, 8)}…</span>
                      <ArrowRight className="mx-1 inline h-3 w-3 text-slate-400" />
                      <span className="font-mono">{m.target_bin_id.slice(0, 8)}…</span>
                    </div>
                    <div className="text-xs text-slate-500">
                      qty {m.quantity} · {m.reason}
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={busyId === m.id}
                    onClick={() => handleApply(m.id)}
                    className="rounded-lg bg-emerald-600 px-3 py-1 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-40"
                  >
                    Apply
                  </button>
                  <button
                    type="button"
                    disabled={busyId === m.id}
                    onClick={() => handleDismiss(m.id)}
                    className="rounded-lg border border-slate-300 px-2 py-1 text-xs font-semibold text-slate-600 hover:bg-slate-100 disabled:opacity-40"
                    aria-label="Dismiss"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </main>
  );
}

function Slice({
  value,
  total,
  color,
  label,
}: {
  value: number;
  total: number;
  color: string;
  label: string;
}) {
  if (!total || !value) return null;
  const pct = (value / total) * 100;
  return (
    <div
      className={`${color} flex items-center justify-center text-[10px] font-semibold text-white`}
      style={{ width: `${pct}%` }}
      title={`${label}: ${value} (${pct.toFixed(1)}%)`}
    >
      {pct > 6 ? label : ""}
    </div>
  );
}

function Legend({ color, label, count }: { color: string; label: string; count: number }) {
  return (
    <div className="flex items-center justify-center gap-1.5">
      <span className={`inline-block h-2 w-2 rounded-full ${color}`} />
      <span className="text-slate-600">{label}</span>
      <span className="font-semibold">{count}</span>
    </div>
  );
}
