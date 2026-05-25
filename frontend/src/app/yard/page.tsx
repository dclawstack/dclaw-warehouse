"use client";

import React, { useEffect, useState } from "react";
import {
  Building2,
  CalendarClock,
  CheckCircle2,
  DoorOpen,
  LogIn,
  LogOut,
  Truck,
} from "lucide-react";
import {
  yard,
  warehouses,
  type Appointment,
  type DockDoor,
  type Warehouse,
  type YardSnapshot,
} from "@/lib/api";

export default function YardPage() {
  const [warehouseList, setWarehouseList] = useState<Warehouse[]>([]);
  const [selectedWh, setSelectedWh] = useState<string>("");
  const [snapshot, setSnapshot] = useState<YardSnapshot | null>(null);
  const [allAppts, setAllAppts] = useState<Appointment[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      const [snap, appts] = await Promise.all([
        yard.status(selectedWh || undefined),
        yard.listAppointments(selectedWh ? { warehouse_id: selectedWh } : {}),
      ]);
      setSnapshot(snap);
      setAllAppts(appts);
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

  async function handle(action: "check-in" | "assign" | "depart", a: Appointment) {
    setBusyId(a.id);
    setError(null);
    try {
      if (action === "check-in") await yard.checkIn(a.id);
      else if (action === "assign") await yard.assignDock(a.id);
      else await yard.depart(a.id);
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Action failed");
    } finally {
      setBusyId(null);
    }
  }

  const inYard = allAppts.filter((a) => a.status === "checked_in" || a.status === "at_dock");
  const scheduled = allAppts.filter((a) => a.status === "scheduled");

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white px-6 py-4 flex items-center gap-3">
        <Building2 className="h-6 w-6 text-indigo-600" />
        <h1 className="text-xl font-bold text-indigo-600">DClaw Warehouse</h1>
      </header>

      <section className="mx-auto max-w-6xl px-6 py-8">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-2xl font-semibold">Yard management</h2>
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
              label="Docks available"
              value={snapshot.docks_available}
              icon={<DoorOpen className="h-4 w-4 text-emerald-600" />}
            />
            <Stat label="Docks occupied" value={snapshot.docks_occupied} />
            <Stat
              label="Trailers in yard"
              value={snapshot.trailers_in_yard}
              icon={<Truck className="h-4 w-4 text-indigo-600" />}
            />
            <Stat label="Upcoming today" value={snapshot.upcoming_today} />
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Dock occupancy" subtitle={`${snapshot?.dock_doors.length ?? 0} doors`}>
            {(snapshot?.dock_doors ?? []).length === 0 ? (
              <p className="text-sm text-slate-500">No dock doors configured.</p>
            ) : (
              <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
                {snapshot!.dock_doors.map((d) => (
                  <DockTile key={d.id} dock={d} />
                ))}
              </div>
            )}
          </Card>

          <Card title="In yard" subtitle={`${inYard.length}`}>
            {inYard.length === 0 ? (
              <p className="text-sm text-slate-500">No trailers in yard.</p>
            ) : (
              <ul className="divide-y">
                {inYard.map((a) => (
                  <li key={a.id} className="flex items-center justify-between py-3 text-sm">
                    <div>
                      <div className="font-mono">{a.trailer_id.slice(0, 8)}…</div>
                      <div className="text-xs text-slate-500">
                        {a.kind} · {a.status}
                        {a.docked_at && ` · at dock since ${new Date(a.docked_at).toLocaleTimeString()}`}
                      </div>
                    </div>
                    <div className="flex gap-2">
                      {a.status === "checked_in" && (
                        <button
                          type="button"
                          disabled={busyId === a.id}
                          onClick={() => handle("assign", a)}
                          className="rounded-lg bg-indigo-600 px-3 py-1 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-40"
                        >
                          Assign dock
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={busyId === a.id}
                        onClick={() => handle("depart", a)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                      >
                        <LogOut className="h-3 w-3" /> Depart
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Scheduled" subtitle={`${scheduled.length} upcoming`}>
            {scheduled.length === 0 ? (
              <p className="text-sm text-slate-500">No scheduled appointments.</p>
            ) : (
              <ul className="divide-y">
                {scheduled.slice(0, 12).map((a) => (
                  <li key={a.id} className="flex items-center justify-between py-3 text-sm">
                    <div>
                      <div className="font-mono">{a.trailer_id.slice(0, 8)}…</div>
                      <div className="flex items-center gap-1 text-xs text-slate-500">
                        <CalendarClock className="h-3 w-3" />
                        {new Date(a.scheduled_at).toLocaleString()} · {a.kind}
                      </div>
                    </div>
                    <button
                      type="button"
                      disabled={busyId === a.id}
                      onClick={() => handle("check-in", a)}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-40"
                    >
                      <LogIn className="h-3 w-3" /> Check in
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Today's roster" subtitle={`${snapshot?.appointments_today.length ?? 0}`}>
            {!snapshot || snapshot.appointments_today.length === 0 ? (
              <p className="text-sm text-slate-500">Nothing scheduled today.</p>
            ) : (
              <ul className="divide-y">
                {snapshot.appointments_today.map((a) => (
                  <li key={a.id} className="flex items-center justify-between py-2 text-sm">
                    <div>
                      <span className="font-mono">{a.trailer_id.slice(0, 8)}…</span>
                      <span className="ml-2 text-xs text-slate-500">
                        {new Date(a.scheduled_at).toLocaleTimeString()}
                      </span>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${statusColor(a.status)}`}
                    >
                      {a.status.replace("_", " ")}
                    </span>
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

function statusColor(s: string) {
  if (s === "departed") return "bg-slate-100 text-slate-600";
  if (s === "at_dock") return "bg-indigo-100 text-indigo-800";
  if (s === "checked_in") return "bg-amber-100 text-amber-800";
  if (s === "no_show" || s === "cancelled") return "bg-red-100 text-red-800";
  return "bg-slate-100 text-slate-700";
}

function DockTile({ dock }: { dock: DockDoor }) {
  const isOpen = dock.status === "available";
  const bg = isOpen
    ? "bg-emerald-50 border-emerald-200"
    : dock.status === "occupied"
      ? "bg-indigo-50 border-indigo-200"
      : "bg-slate-100 border-slate-200";
  return (
    <div
      className={`rounded-lg border ${bg} px-2 py-3 text-center`}
      title={`${dock.kind} · ${dock.status}`}
    >
      <div className="text-xs font-semibold">#{dock.number}</div>
      <div className="text-[10px] uppercase tracking-wide text-slate-500">{dock.kind}</div>
      <div className="mt-1">
        {isOpen ? (
          <DoorOpen className="mx-auto h-4 w-4 text-emerald-600" />
        ) : dock.status === "occupied" ? (
          <Truck className="mx-auto h-4 w-4 text-indigo-600" />
        ) : (
          <CheckCircle2 className="mx-auto h-4 w-4 text-slate-500" />
        )}
      </div>
    </div>
  );
}

function Stat({
  label,
  value,
  icon,
}: {
  label: string;
  value: number;
  icon?: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border bg-white p-4 shadow-sm">
      <div className="flex items-center justify-between text-xs uppercase tracking-wide text-slate-500">
        <span>{label}</span>
        {icon}
      </div>
      <div className="mt-2 text-2xl font-semibold">{value}</div>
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
