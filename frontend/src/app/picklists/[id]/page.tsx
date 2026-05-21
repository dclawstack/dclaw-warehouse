"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Building2, MapPin, Route, Zap } from "lucide-react";
import { picking, type PickList, type PickRoute } from "@/lib/api";

export default function PicklistDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params?.id;
  const [picklist, setPicklist] = useState<PickList | null>(null);
  const [route, setRoute] = useState<PickRoute | null>(null);
  const [optimizing, setOptimizing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    if (!id) return;
    try {
      const [pl, r] = await Promise.all([picking.get(id), picking.route(id)]);
      setPicklist(pl);
      setRoute(r);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load picklist");
    }
  }

  useEffect(() => {
    void refresh();
  }, [id]);

  async function handleOptimize() {
    if (!id) return;
    setOptimizing(true);
    setError(null);
    try {
      const r = await picking.optimize(id);
      setRoute(r);
      const pl = await picking.get(id);
      setPicklist(pl);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Optimization failed");
    } finally {
      setOptimizing(false);
    }
  }

  if (!picklist || !route) {
    return (
      <main className="min-h-screen bg-slate-50 px-6 py-10">
        <p className="text-sm text-slate-500">Loading picklist…</p>
        {error && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}
      </main>
    );
  }

  const minutesEstimate = (route.total_distance / 60).toFixed(1);

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white px-6 py-4 flex items-center gap-3">
        <Building2 className="h-6 w-6 text-indigo-600" />
        <h1 className="text-xl font-bold text-indigo-600">DClaw Warehouse</h1>
      </header>

      <section className="mx-auto max-w-4xl px-6 py-10">
        <div className="mb-6 flex items-center justify-between">
          <div>
            <h2 className="text-2xl font-semibold">{picklist.reference}</h2>
            <div className="mt-1 flex items-center gap-3 text-xs text-slate-500">
              <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2 py-0.5 text-indigo-700">
                {picklist.status}
              </span>
              <span>strategy: {picklist.strategy}</span>
              {picklist.assigned_to && <span>assignee: {picklist.assigned_to}</span>}
            </div>
          </div>
          <button
            type="button"
            onClick={handleOptimize}
            disabled={optimizing}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Zap className="h-4 w-4" />
            {optimizing ? "Optimizing…" : "Re-optimize route"}
          </button>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}

        <div className="mb-6 grid gap-3 sm:grid-cols-4">
          <Stat label="Stops" value={route.stops.length.toString()} icon={<MapPin className="h-4 w-4" />} />
          <Stat label="Walk distance" value={route.total_distance.toString()} icon={<Route className="h-4 w-4" />} />
          <Stat label="Saved vs. raw" value={`${route.distance_saved}`} hint={`seed ${route.seed_distance}`} />
          <Stat label="Walk time (est.)" value={`${minutesEstimate} min`} hint="60 units/min" />
        </div>

        <div className="rounded-xl border bg-white shadow-sm">
          <div className="border-b px-6 py-3 text-sm font-semibold">Pick route</div>
          {route.stops.length === 0 ? (
            <p className="p-6 text-sm text-slate-500">No bin-assigned lines on this picklist.</p>
          ) : (
            <ol className="divide-y">
              {route.stops.map((s) => (
                <li key={s.line_id} className="flex items-center gap-4 px-6 py-4">
                  <div className="flex h-8 w-8 items-center justify-center rounded-full bg-indigo-100 text-sm font-semibold text-indigo-700">
                    {s.sequence + 1}
                  </div>
                  <div className="flex-1">
                    <div className="text-sm font-mono">{s.bin_code ?? "—"}</div>
                    <div className="text-xs text-slate-500">
                      aisle {s.aisle ?? "—"} · rack {s.rack ?? "—"} · shelf {s.shelf ?? "—"}
                    </div>
                  </div>
                  <div className="text-sm font-semibold text-slate-700">qty {s.quantity}</div>
                </li>
              ))}
            </ol>
          )}
        </div>
      </section>
    </main>
  );
}

function Stat({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: string;
  hint?: string;
  icon?: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border bg-white p-4 shadow-sm">
      <div className="flex items-center justify-between text-xs uppercase tracking-wide text-slate-500">
        <span>{label}</span>
        {icon}
      </div>
      <div className="mt-2 text-2xl font-semibold">{value}</div>
      {hint && <div className="mt-1 text-xs text-slate-400">{hint}</div>}
    </div>
  );
}
