"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  Building2,
  CheckCircle2,
  Cpu,
  Radio,
  Settings2,
  Zap,
} from "lucide-react";
import {
  warehouses,
  wcs,
  type SortationRule,
  type Warehouse,
  type WCSCommand,
  type WCSDevice,
  type WCSEvent,
} from "@/lib/api";

export default function WCSPage() {
  const [warehouseList, setWarehouseList] = useState<Warehouse[]>([]);
  const [selectedWh, setSelectedWh] = useState<string>("");
  const [devices, setDevices] = useState<WCSDevice[]>([]);
  const [commands, setCommands] = useState<WCSCommand[]>([]);
  const [events, setEvents] = useState<WCSEvent[]>([]);
  const [rules, setRules] = useState<SortationRule[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  async function refresh() {
    try {
      const [d, c, e, r] = await Promise.all([
        wcs.listDevices(selectedWh || undefined),
        wcs.listCommands(),
        wcs.listEvents(),
        wcs.listRules(),
      ]);
      setDevices(d);
      setCommands(c);
      setEvents(e);
      setRules(r);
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

  async function handleAck(id: string) {
    setBusyId(id);
    setError(null);
    try {
      await wcs.ack(id, true);
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Ack failed");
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
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-2xl font-semibold">Warehouse Control System</h2>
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
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Devices" subtitle={`${devices.length}`}>
            {devices.length === 0 ? (
              <p className="text-sm text-slate-500">No devices registered.</p>
            ) : (
              <ul className="divide-y">
                {devices.map((d) => (
                  <li key={d.id} className="flex items-center justify-between py-3 text-sm">
                    <div className="flex items-center gap-3">
                      <DeviceIcon kind={d.kind} />
                      <div>
                        <div className="font-semibold font-mono">{d.code}</div>
                        <div className="text-xs text-slate-500">
                          {d.kind}
                          {d.kind === "sorter" && ` · ${d.lanes_count} lanes`}
                        </div>
                      </div>
                    </div>
                    <StatusPill status={d.status} />
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Recent commands" subtitle={`${commands.length}`}>
            {commands.length === 0 ? (
              <p className="text-sm text-slate-500">No commands yet.</p>
            ) : (
              <ul className="divide-y">
                {commands.slice(0, 10).map((c) => (
                  <li key={c.id} className="flex items-center justify-between py-3 text-sm">
                    <div>
                      <div className="font-mono">{c.kind}</div>
                      <div className="text-xs text-slate-500">
                        device {c.device_id.slice(0, 8)}…
                        {c.error && <span className="ml-2 text-red-600">· {c.error}</span>}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusPill status={c.status} />
                      {c.status === "dispatched" && (
                        <button
                          type="button"
                          disabled={busyId === c.id}
                          onClick={() => handleAck(c.id)}
                          className="rounded-lg bg-emerald-600 px-2 py-1 text-[10px] font-semibold text-white hover:bg-emerald-700 disabled:opacity-40"
                        >
                          Ack
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Telemetry" subtitle={`${events.length} events`}>
            {events.length === 0 ? (
              <p className="text-sm text-slate-500">No telemetry recorded.</p>
            ) : (
              <ul className="divide-y">
                {events.slice(0, 10).map((e) => (
                  <li key={e.id} className="py-3 text-sm">
                    <div className="flex items-center justify-between">
                      <span className="font-mono">{e.kind}</span>
                      <span className="text-xs text-slate-400">
                        {new Date(e.occurred_at).toLocaleString()}
                      </span>
                    </div>
                    {Object.keys(e.payload).length > 0 && (
                      <div className="mt-1 truncate text-xs text-slate-500">
                        {JSON.stringify(e.payload)}
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Sortation rules" subtitle={`${rules.length}`}>
            {rules.length === 0 ? (
              <p className="text-sm text-slate-500">No rules defined.</p>
            ) : (
              <ul className="divide-y">
                {rules.slice(0, 12).map((r) => (
                  <li key={r.id} className="flex items-center justify-between py-2 text-sm">
                    <div>
                      <div className="font-mono">
                        {r.sku_code_pattern ?? `sku ${r.sku_id?.slice(0, 8)}…`}
                      </div>
                      <div className="text-xs text-slate-500">
                        device {r.device_id.slice(0, 8)}… · priority {r.priority}
                      </div>
                    </div>
                    <div className="rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold text-indigo-800">
                      lane {r.lane}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </section>
    </main>
  );
}

function DeviceIcon({ kind }: { kind: string }) {
  if (kind === "sorter") return <Settings2 className="h-4 w-4 text-indigo-600" />;
  if (kind === "agv" || kind === "amr") return <Cpu className="h-4 w-4 text-emerald-600" />;
  if (kind === "pick_to_light") return <Zap className="h-4 w-4 text-amber-600" />;
  if (kind === "scale") return <Activity className="h-4 w-4 text-slate-600" />;
  return <Radio className="h-4 w-4 text-slate-500" />;
}

function StatusPill({ status }: { status: string }) {
  const color =
    status === "online" || status === "acknowledged"
      ? "bg-emerald-100 text-emerald-800"
      : status === "dispatched"
        ? "bg-indigo-100 text-indigo-800"
        : status === "fault" || status === "failed"
          ? "bg-red-100 text-red-800"
          : status === "maintenance"
            ? "bg-amber-100 text-amber-800"
            : "bg-slate-100 text-slate-700";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${color}`}
    >
      {status === "acknowledged" && <CheckCircle2 className="h-3 w-3" />}
      {status}
    </span>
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
