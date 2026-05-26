"use client";

import React, { useEffect, useState } from "react";
import {
  Building2,
  CheckCircle2,
  PackageOpen,
  RotateCcw,
  Sparkles,
  TrendingDown,
} from "lucide-react";
import { returns, type ReturnDoc, type ReturnsStats } from "@/lib/api";

const CONDITIONS = ["new", "sealed", "like_new", "opened", "damaged", "destroyed"] as const;
const DISPOSITIONS = ["restock", "dispose", "repair", "donate"] as const;

export default function ReturnsPage() {
  const [open, setOpen] = useState<ReturnDoc[]>([]);
  const [inspecting, setInspecting] = useState<ReturnDoc[]>([]);
  const [recent, setRecent] = useState<ReturnDoc[]>([]);
  const [stats, setStats] = useState<ReturnsStats | null>(null);
  const [editing, setEditing] = useState<Record<string, { condition: string; disposition: string }>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      const [o, i, r, s] = await Promise.all([
        returns.list("open"),
        returns.list("inspecting"),
        returns.list("applied"),
        returns.stats(),
      ]);
      setOpen(o);
      setInspecting(i);
      setRecent(r.slice(0, 5));
      setStats(s);
      setError(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load returns");
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  function setLineCondition(lineId: string, condition: string) {
    setEditing((p) => ({
      ...p,
      [lineId]: { condition, disposition: p[lineId]?.disposition ?? "" },
    }));
  }

  function setLineDisposition(lineId: string, disposition: string) {
    setEditing((p) => ({
      ...p,
      [lineId]: { condition: p[lineId]?.condition ?? "", disposition },
    }));
  }

  async function handleInspect(ret: ReturnDoc) {
    const payload = ret.lines
      .map((l) => editing[l.id])
      .filter((e) => e?.condition);
    if (payload.length === 0) {
      setError("Pick a condition for at least one line before inspecting.");
      return;
    }
    setBusyId(ret.id);
    setError(null);
    try {
      await returns.inspect(
        ret.id,
        ret.lines
          .filter((l) => editing[l.id]?.condition)
          .map((l) => ({
            line_id: l.id,
            condition_assessed: editing[l.id].condition,
            disposition: editing[l.id].disposition || undefined,
          })),
      );
      setEditing({});
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Inspect failed");
    } finally {
      setBusyId(null);
    }
  }

  async function handleApply(id: string) {
    setBusyId(id);
    setError(null);
    try {
      await returns.apply(id);
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Apply failed");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white px-6 py-4 flex items-center gap-3">
        <Building2 className="h-6 w-6 text-indigo-600" />
        <h1 className="text-xl font-bold text-indigo-600">DClaw Warehouse</h1>
      </header>

      <section className="mx-auto max-w-6xl px-6 py-8">
        <div className="mb-6 flex items-center gap-3">
          <RotateCcw className="h-6 w-6 text-indigo-600" />
          <h2 className="text-2xl font-semibold">Returns</h2>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}

        {stats && (
          <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat
              label="Lines processed"
              value={stats.total_lines}
              hint={`${stats.total_units} units`}
            />
            <Stat
              label="Restocked"
              value={stats.restock_units}
              hint={`${(stats.restock_rate * 100).toFixed(1)}% of returned units`}
              icon={<CheckCircle2 className="h-4 w-4 text-emerald-600" />}
            />
            <Stat
              label="Disposed"
              value={stats.by_disposition.dispose ?? 0}
              hint="lines written off"
              icon={<TrendingDown className="h-4 w-4 text-amber-600" />}
            />
            <Stat
              label="Top reason"
              value={stats.top_reasons[0]?.reason ?? "—"}
              hint={
                stats.top_reasons[0]
                  ? `${stats.top_reasons[0].count} returns`
                  : "no data yet"
              }
            />
          </div>
        )}

        <div className="space-y-6">
          <Card title="Open" subtitle={`${open.length} awaiting inspection`}>
            {open.length === 0 ? (
              <p className="text-sm text-slate-500">No open returns.</p>
            ) : (
              <ul className="space-y-3">
                {open.map((ret) => (
                  <ReturnCard
                    key={ret.id}
                    ret={ret}
                    editing={editing}
                    onCondition={setLineCondition}
                    onDisposition={setLineDisposition}
                    busy={busyId === ret.id}
                    onInspect={() => handleInspect(ret)}
                  />
                ))}
              </ul>
            )}
          </Card>

          <Card title="Inspecting" subtitle={`${inspecting.length} ready to apply`}>
            {inspecting.length === 0 ? (
              <p className="text-sm text-slate-500">Nothing inspected yet.</p>
            ) : (
              <ul className="space-y-3">
                {inspecting.map((ret) => (
                  <li
                    key={ret.id}
                    className="rounded-lg border border-slate-200 p-4"
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="font-mono text-sm font-semibold">
                          {ret.reference}
                        </div>
                        <div className="text-xs text-slate-500">
                          {ret.customer_name ?? "—"} · {ret.lines.length} line(s)
                        </div>
                      </div>
                      <button
                        type="button"
                        disabled={busyId === ret.id}
                        onClick={() => handleApply(ret.id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-40"
                      >
                        Apply dispositions
                      </button>
                    </div>
                    <div className="mt-3 grid grid-cols-1 gap-2 text-xs sm:grid-cols-2">
                      {ret.lines.map((l) => (
                        <div
                          key={l.id}
                          className="rounded-md bg-slate-50 px-3 py-2"
                        >
                          <div className="font-mono text-slate-600">
                            {l.sku_id.slice(0, 8)}… × {l.quantity}
                          </div>
                          <div className="mt-0.5 text-slate-500">
                            {l.condition_assessed ?? "—"} →{" "}
                            <span className="font-semibold text-slate-700">
                              {l.disposition ?? "—"}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {recent.length > 0 && (
            <Card title="Recently applied" subtitle={`${recent.length}`}>
              <ul className="divide-y">
                {recent.map((ret) => (
                  <li
                    key={ret.id}
                    className="flex items-center justify-between py-2 text-sm"
                  >
                    <div>
                      <span className="font-mono">{ret.reference}</span>
                      <span className="ml-2 text-xs text-slate-500">
                        {ret.lines.length} line(s)
                      </span>
                    </div>
                    <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-emerald-800">
                      applied
                    </span>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>
      </section>
    </main>
  );
}

function ReturnCard({
  ret,
  editing,
  onCondition,
  onDisposition,
  busy,
  onInspect,
}: {
  ret: ReturnDoc;
  editing: Record<string, { condition: string; disposition: string }>;
  onCondition: (lineId: string, c: string) => void;
  onDisposition: (lineId: string, d: string) => void;
  busy: boolean;
  onInspect: () => void;
}) {
  return (
    <li className="rounded-lg border border-slate-200 p-4">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2">
            <PackageOpen className="h-4 w-4 text-indigo-600" />
            <span className="font-mono text-sm font-semibold">{ret.reference}</span>
          </div>
          <div className="mt-0.5 text-xs text-slate-500">
            {ret.customer_name ?? "—"}
            {ret.customer_notes && ` · ${ret.customer_notes}`}
          </div>
        </div>
        <button
          type="button"
          onClick={onInspect}
          disabled={busy}
          className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-40"
        >
          <Sparkles className="h-3 w-3" /> Save inspection
        </button>
      </div>
      <ul className="space-y-2">
        {ret.lines.map((l) => (
          <li key={l.id} className="rounded-md bg-slate-50 p-3 text-xs">
            <div className="mb-2 grid grid-cols-1 gap-1 sm:grid-cols-[1fr_auto_auto]">
              <div>
                <div className="font-mono text-slate-700">
                  {l.sku_id.slice(0, 8)}… × {l.quantity}
                </div>
                <div className="text-slate-500">
                  reason: <span className="font-mono">{l.return_reason}</span>
                  {l.condition_reported && (
                    <> · customer says: <span className="font-mono">{l.condition_reported}</span></>
                  )}
                </div>
              </div>
              <select
                value={editing[l.id]?.condition ?? ""}
                onChange={(e) => onCondition(l.id, e.target.value)}
                className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
              >
                <option value="">Assess condition…</option>
                {CONDITIONS.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <select
                value={editing[l.id]?.disposition ?? ""}
                onChange={(e) => onDisposition(l.id, e.target.value)}
                className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
              >
                <option value="">Auto (suggest)</option>
                {DISPOSITIONS.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>
          </li>
        ))}
      </ul>
    </li>
  );
}

function Stat({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: number | string;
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

function Card({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border bg-white p-5 shadow-sm">
      <div className="mb-3 flex items-baseline justify-between">
        <h3 className="text-sm font-semibold">{title}</h3>
        {subtitle && <span className="text-xs text-slate-400">{subtitle}</span>}
      </div>
      {children}
    </div>
  );
}
