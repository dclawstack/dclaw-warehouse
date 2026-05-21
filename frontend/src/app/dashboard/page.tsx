"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  Building2,
  Pause,
  RefreshCw,
  TrendingUp,
} from "lucide-react";
import { inventory, warehouses, type DashboardSnapshot, type Warehouse } from "@/lib/api";

const REFRESH_INTERVAL_MS = 10_000;

export default function DashboardPage() {
  const [snapshot, setSnapshot] = useState<DashboardSnapshot | null>(null);
  const [warehouseList, setWarehouseList] = useState<Warehouse[]>([]);
  const [selectedWh, setSelectedWh] = useState<string>("");
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      const snap = await inventory.dashboard(selectedWh || undefined);
      setSnapshot(snap);
      setUpdatedAt(new Date());
      setError(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Dashboard refresh failed");
    }
  }

  useEffect(() => {
    void (async () => {
      try {
        setWarehouseList(await warehouses.list());
      } catch {
        /* ignore */
      }
    })();
  }, []);

  useEffect(() => {
    void refresh();
  }, [selectedWh]);

  useEffect(() => {
    if (!autoRefresh) return;
    const id = setInterval(() => void refresh(), REFRESH_INTERVAL_MS);
    return () => clearInterval(id);
  }, [autoRefresh, selectedWh]);

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white px-6 py-4 flex items-center gap-3">
        <Building2 className="h-6 w-6 text-indigo-600" />
        <h1 className="text-xl font-bold text-indigo-600">DClaw Warehouse</h1>
        <span className="ml-3 text-xs uppercase tracking-wide text-slate-400">Live ops</span>
      </header>

      <section className="mx-auto max-w-6xl px-6 py-8">
        <div className="mb-6 flex items-center justify-between gap-3 flex-wrap">
          <h2 className="text-2xl font-semibold">Operations dashboard</h2>
          <div className="flex items-center gap-2">
            <select
              value={selectedWh}
              onChange={(e) => setSelectedWh(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All warehouses</option>
              {warehouseList.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.code} — {w.name}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => setAutoRefresh((x) => !x)}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium hover:bg-slate-50"
            >
              {autoRefresh ? <Pause className="h-3 w-3" /> : <Activity className="h-3 w-3" />}
              {autoRefresh ? "Pause auto-refresh" : "Resume"}
            </button>
            <button
              type="button"
              onClick={() => void refresh()}
              className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <RefreshCw className="h-3 w-3" />
              Refresh
            </button>
          </div>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}

        {updatedAt && (
          <p className="mb-6 text-xs text-slate-400">Updated {updatedAt.toLocaleTimeString()}</p>
        )}

        {!snapshot ? (
          <p className="text-sm text-slate-500">Loading…</p>
        ) : (
          <>
            <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Stat
                label="Inbound — open ASNs"
                value={snapshot.inbound.open_asns}
                hint={`${snapshot.inbound.open_asn_units} units expected`}
                icon={<ArrowDown className="h-4 w-4 text-blue-600" />}
              />
              <Stat
                label="Pending putaway"
                value={snapshot.inbound.pending_putaway_tasks}
                hint={`${snapshot.inbound.pending_putaway_units} units · ${snapshot.inbound.cross_dock_tasks} cross-dock`}
              />
              <Stat
                label="Outbound — open orders"
                value={snapshot.outbound.open_orders}
                hint={`${snapshot.outbound.open_order_units} units to fulfil`}
                icon={<ArrowUp className="h-4 w-4 text-emerald-600" />}
              />
              <Stat
                label="In-progress picklists"
                value={snapshot.outbound.in_progress_picklists}
                hint="active on the floor"
              />
            </div>

            <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Stat
                label="SKUs in stock"
                value={`${snapshot.inventory.skus_in_stock} / ${snapshot.inventory.total_skus}`}
                hint={`${snapshot.inventory.total_units_on_hand.toLocaleString()} units on hand`}
                icon={<TrendingUp className="h-4 w-4 text-indigo-600" />}
              />
              <Stat
                label="Low-stock SKUs"
                value={snapshot.inventory.low_stock_skus}
                hint="qty < 10"
              />
              <Stat
                label="On-hold putaway"
                value={snapshot.alerts.on_hold_putaway_tasks}
                hint="quality / damage"
                icon={
                  snapshot.alerts.on_hold_putaway_tasks > 0 ? (
                    <AlertTriangle className="h-4 w-4 text-amber-600" />
                  ) : undefined
                }
              />
              <Stat
                label="Near-empty bins"
                value={snapshot.alerts.near_empty_bins}
                hint="qty between 1 and 4"
              />
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Zone fill" subtitle={`${snapshot.zones.length} zones`}>
                {snapshot.zones.length === 0 ? (
                  <p className="text-sm text-slate-500">No zones yet.</p>
                ) : (
                  <ul className="space-y-3">
                    {snapshot.zones.map((z) => (
                      <li key={z.zone_id}>
                        <div className="mb-1 flex items-center justify-between text-xs">
                          <span className="font-mono text-slate-700">
                            {z.zone_code}{" "}
                            <span className="ml-1 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] uppercase tracking-wide text-slate-500">
                              {z.zone_kind}
                            </span>
                          </span>
                          <span className="font-mono text-slate-500">
                            {z.total_load} / {z.total_capacity || "∞"}
                          </span>
                        </div>
                        <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                          <div
                            className={`h-full ${
                              z.fill_ratio > 0.9
                                ? "bg-red-500"
                                : z.fill_ratio > 0.7
                                  ? "bg-amber-500"
                                  : "bg-indigo-500"
                            }`}
                            style={{ width: `${Math.min(100, z.fill_ratio * 100)}%` }}
                          />
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>

              <Card title="Top SKUs on hand">
                {snapshot.inventory.top_skus.length === 0 ? (
                  <p className="text-sm text-slate-500">No stock yet.</p>
                ) : (
                  <ul className="divide-y">
                    {snapshot.inventory.top_skus.map((s) => (
                      <li key={s.code} className="flex items-center justify-between py-2 text-sm">
                        <span className="font-mono">{s.code}</span>
                        <span className="font-semibold">
                          {s.total_quantity.toLocaleString()}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>

              <Card title="Low-stock alerts">
                {snapshot.inventory.low_stock_examples.length === 0 ? (
                  <p className="text-sm text-slate-500">Nothing below threshold.</p>
                ) : (
                  <ul className="divide-y">
                    {snapshot.inventory.low_stock_examples.map((s) => (
                      <li key={s.code} className="flex items-center justify-between py-2 text-sm">
                        <span className="font-mono">{s.code}</span>
                        <span className="font-semibold text-amber-700">{s.total_quantity}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </div>
          </>
        )}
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
