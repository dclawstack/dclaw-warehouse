"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  BatteryLow,
  Bot,
  Building2,
  CheckCircle2,
  Cpu,
  Plane,
  Truck,
  Zap,
} from "lucide-react";
import {
  robotics,
  warehouses,
  type FleetSnapshot,
  type Robot,
  type RobotTask,
  type Warehouse,
} from "@/lib/api";

const REFRESH_MS = 8000;

export default function RoboticsPage() {
  const [warehouseList, setWarehouseList] = useState<Warehouse[]>([]);
  const [selectedWh, setSelectedWh] = useState<string>("");
  const [snapshot, setSnapshot] = useState<FleetSnapshot | null>(null);
  const [tasks, setTasks] = useState<RobotTask[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  async function refresh() {
    try {
      const [snap, t] = await Promise.all([
        robotics.fleet(selectedWh || undefined),
        robotics.listTasks(selectedWh || undefined, 30),
      ]);
      setSnapshot(snap);
      setTasks(t);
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

  useEffect(() => {
    const id = setInterval(() => void refresh(), REFRESH_MS);
    return () => clearInterval(id);
  }, [selectedWh]);

  async function handleAck(id: string, success: boolean) {
    setBusyId(id);
    setError(null);
    try {
      await robotics.ack(id, success, success ? undefined : "manual fail");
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
          <h2 className="text-2xl font-semibold">Robotics</h2>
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

        {snapshot && (
          <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat
              label="Fleet size"
              value={snapshot.robots.length}
              hint={Object.entries(snapshot.by_status)
                .map(([k, v]) => `${v} ${k}`)
                .join(" · ") || "—"}
              icon={<Bot className="h-4 w-4 text-indigo-600" />}
            />
            <Stat
              label="Avg battery"
              value={`${snapshot.avg_battery_pct}%`}
              hint="lower below 30 = charge soon"
              icon={
                snapshot.avg_battery_pct < 30 ? (
                  <BatteryLow className="h-4 w-4 text-red-600" />
                ) : (
                  <Zap className="h-4 w-4 text-emerald-600" />
                )
              }
            />
            <Stat
              label="In flight"
              value={snapshot.in_flight_tasks}
              hint={`${snapshot.queued_tasks} queued`}
              icon={<Activity className="h-4 w-4 text-indigo-600" />}
            />
            <Stat
              label="Completed today"
              value={snapshot.completed_today}
              icon={<CheckCircle2 className="h-4 w-4 text-emerald-600" />}
            />
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Fleet" subtitle={`${snapshot?.robots.length ?? 0} robots`}>
            {!snapshot || snapshot.robots.length === 0 ? (
              <p className="text-sm text-slate-500">No robots registered.</p>
            ) : (
              <ul className="divide-y">
                {snapshot.robots.map((r) => (
                  <li key={r.id} className="flex items-center justify-between py-3 text-sm">
                    <div className="flex items-center gap-3">
                      <RobotIcon kind={r.kind} />
                      <div>
                        <div className="font-semibold font-mono">{r.code}</div>
                        <div className="text-xs text-slate-500">{r.kind}</div>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <Battery pct={r.battery_pct} />
                      <StatusPill status={r.status} />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Recent tasks" subtitle={`${tasks.length}`}>
            {tasks.length === 0 ? (
              <p className="text-sm text-slate-500">No tasks yet.</p>
            ) : (
              <ul className="divide-y">
                {tasks.slice(0, 12).map((t) => (
                  <li key={t.id} className="flex items-center justify-between py-3 text-sm">
                    <div>
                      <div className="font-mono">
                        {t.kind} {t.quantity > 0 && `× ${t.quantity}`}
                      </div>
                      <div className="text-xs text-slate-500">
                        robot{" "}
                        {t.assigned_robot_id
                          ? t.assigned_robot_id.slice(0, 8) + "…"
                          : "—"}
                        {t.error && <span className="ml-2 text-red-600">· {t.error}</span>}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusPill status={t.status} />
                      {(t.status === "dispatched" || t.status === "in_progress") && (
                        <>
                          <button
                            type="button"
                            disabled={busyId === t.id}
                            onClick={() => handleAck(t.id, true)}
                            className="rounded-lg bg-emerald-600 px-2 py-1 text-[10px] font-semibold text-white hover:bg-emerald-700 disabled:opacity-40"
                          >
                            Complete
                          </button>
                          <button
                            type="button"
                            disabled={busyId === t.id}
                            onClick={() => handleAck(t.id, false)}
                            className="rounded-lg border border-slate-300 px-2 py-1 text-[10px] font-semibold text-slate-600 hover:bg-slate-100 disabled:opacity-40"
                          >
                            Fail
                          </button>
                        </>
                      )}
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

function RobotIcon({ kind }: { kind: string }) {
  if (kind === "arm") return <Cpu className="h-4 w-4 text-amber-600" />;
  if (kind === "agv") return <Truck className="h-4 w-4 text-indigo-600" />;
  if (kind === "drone") return <Plane className="h-4 w-4 text-emerald-600" />;
  return <Bot className="h-4 w-4 text-indigo-600" />;
}

function Battery({ pct }: { pct: number }) {
  const color =
    pct < 20 ? "bg-red-500" : pct < 40 ? "bg-amber-500" : "bg-emerald-500";
  return (
    <div className="flex items-center gap-1 text-xs text-slate-600">
      <div className="h-1.5 w-12 overflow-hidden rounded-full bg-slate-100">
        <div className={`h-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="font-mono">{pct}%</span>
    </div>
  );
}

function StatusPill({ status }: { status: string }) {
  const color =
    status === "idle" || status === "complete"
      ? "bg-emerald-100 text-emerald-800"
      : status === "busy" || status === "dispatched" || status === "in_progress"
        ? "bg-indigo-100 text-indigo-800"
        : status === "charging"
          ? "bg-amber-100 text-amber-800"
          : status === "fault" || status === "failed"
            ? "bg-red-100 text-red-800"
            : "bg-slate-100 text-slate-700";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${color}`}
    >
      {status}
    </span>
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
