"use client";

import React, { useEffect, useState } from "react";
import { Building2, Trophy, Users, CalendarClock, TrendingUp, AlertCircle } from "lucide-react";
import {
  labor,
  type LaborForecast,
  type Shift,
  type Worker,
  type WorkerProductivity,
} from "@/lib/api";

export default function LaborPage() {
  const [workers, setWorkers] = useState<Worker[]>([]);
  const [shifts, setShifts] = useState<Shift[]>([]);
  const [leaderboard, setLeaderboard] = useState<WorkerProductivity[]>([]);
  const [forecast, setForecast] = useState<LaborForecast | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  async function refresh() {
    try {
      const [w, s, lb, f] = await Promise.all([
        labor.listWorkers(),
        labor.listShifts(),
        labor.leaderboard(7),
        labor.forecast(),
      ]);
      setWorkers(w);
      setShifts(s);
      setLeaderboard(lb);
      setForecast(f);
      setError(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load");
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function handleClockToggle(s: Shift) {
    setBusyId(s.id);
    setError(null);
    try {
      if (s.status === "scheduled") await labor.clockIn(s.id);
      else if (s.status === "active") await labor.clockOut(s.id);
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Clock action failed");
    } finally {
      setBusyId(null);
    }
  }

  const activeShifts = shifts.filter((s) => s.status === "active");
  const upcomingShifts = shifts.filter((s) => s.status === "scheduled").slice(0, 8);
  const workerById = Object.fromEntries(workers.map((w) => [w.id, w]));

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white px-6 py-4 flex items-center gap-3">
        <Building2 className="h-6 w-6 text-indigo-600" />
        <h1 className="text-xl font-bold text-indigo-600">DClaw Warehouse</h1>
      </header>

      <section className="mx-auto max-w-6xl px-6 py-8">
        <h2 className="mb-6 text-2xl font-semibold">Labor management</h2>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}

        {forecast && (
          <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat
              label="Forecast (next day)"
              value={Math.round(forecast.forecast_next_day_units).toLocaleString()}
              hint={`MA over ${forecast.days_with_data}/${forecast.lookback_days} days`}
              icon={<TrendingUp className="h-4 w-4 text-indigo-600" />}
            />
            <Stat
              label="Required workers"
              value={forecast.required_workers.toString()}
              hint={`@ ${forecast.target_picks_per_worker_per_day} units/worker/day`}
            />
            <Stat
              label="Scheduled today"
              value={forecast.scheduled_workers_today.toString()}
              hint={forecast.scheduled_workers_today === 0 ? "no one scheduled" : "shifts overlap today"}
              icon={<Users className="h-4 w-4 text-emerald-600" />}
            />
            <Stat
              label="Capacity gap"
              value={
                forecast.capacity_gap > 0
                  ? `+${forecast.capacity_gap}`
                  : forecast.capacity_gap.toString()
              }
              hint={forecast.capacity_gap > 0 ? "understaffed" : "covered"}
              icon={
                forecast.capacity_gap > 0 ? (
                  <AlertCircle className="h-4 w-4 text-amber-600" />
                ) : undefined
              }
            />
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Productivity leaderboard" subtitle="last 7 days · units/hour">
            {leaderboard.length === 0 ? (
              <p className="text-sm text-slate-500">No completed work yet.</p>
            ) : (
              <ol className="divide-y">
                {leaderboard.slice(0, 10).map((p, i) => (
                  <li key={p.worker_id} className="flex items-center gap-3 py-3 text-sm">
                    <div className="flex h-7 w-7 items-center justify-center rounded-full bg-indigo-100 text-xs font-semibold text-indigo-700">
                      {i === 0 ? <Trophy className="h-4 w-4 text-amber-500" /> : i + 1}
                    </div>
                    <div className="flex-1">
                      <div className="font-semibold">{p.name}</div>
                      <div className="text-xs text-slate-500 font-mono">{p.code} · {p.role}</div>
                    </div>
                    <div className="text-right">
                      <div className="font-semibold">{p.units_per_hour}</div>
                      <div className="text-xs text-slate-400">
                        {p.units_picked + p.units_put_away} units · {p.shift_hours} h
                      </div>
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </Card>

          <Card
            title="Active shifts"
            subtitle={`${activeShifts.length} clocked in`}
          >
            {activeShifts.length === 0 ? (
              <p className="text-sm text-slate-500">No one is clocked in.</p>
            ) : (
              <ul className="divide-y">
                {activeShifts.map((s) => {
                  const w = workerById[s.worker_id];
                  return (
                    <li key={s.id} className="flex items-center justify-between py-3">
                      <div>
                        <div className="text-sm font-semibold">{w?.name ?? s.worker_id.slice(0, 8)}</div>
                        <div className="text-xs text-slate-500">
                          since {new Date(s.actual_start ?? s.scheduled_start).toLocaleTimeString()}
                        </div>
                      </div>
                      <button
                        type="button"
                        disabled={busyId === s.id}
                        onClick={() => handleClockToggle(s)}
                        className="rounded-lg bg-slate-200 px-3 py-1 text-xs font-semibold hover:bg-slate-300 disabled:opacity-40"
                      >
                        Clock out
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>

          <Card
            title="Upcoming shifts"
            subtitle={`${upcomingShifts.length} scheduled`}
          >
            {upcomingShifts.length === 0 ? (
              <p className="text-sm text-slate-500">No scheduled shifts.</p>
            ) : (
              <ul className="divide-y">
                {upcomingShifts.map((s) => {
                  const w = workerById[s.worker_id];
                  return (
                    <li
                      key={s.id}
                      className="flex items-center justify-between py-3 text-sm"
                    >
                      <div>
                        <div className="font-semibold">{w?.name ?? s.worker_id.slice(0, 8)}</div>
                        <div className="text-xs text-slate-500 flex items-center gap-1">
                          <CalendarClock className="h-3 w-3" />
                          {new Date(s.scheduled_start).toLocaleString()}
                        </div>
                      </div>
                      <button
                        type="button"
                        disabled={busyId === s.id}
                        onClick={() => handleClockToggle(s)}
                        className="rounded-lg bg-indigo-600 px-3 py-1 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-40"
                      >
                        Clock in
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>

          <Card title="Roster" subtitle={`${workers.length} workers`}>
            {workers.length === 0 ? (
              <p className="text-sm text-slate-500">No workers yet.</p>
            ) : (
              <ul className="divide-y">
                {workers.slice(0, 12).map((w) => (
                  <li key={w.id} className="flex items-center justify-between py-2 text-sm">
                    <div>
                      <div className="font-semibold">{w.name}</div>
                      <div className="text-xs text-slate-500 font-mono">{w.code}</div>
                    </div>
                    <div className="flex items-center gap-2 text-xs">
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-slate-700">
                        {w.role}
                      </span>
                      {!w.is_active && (
                        <span className="rounded-full bg-amber-100 px-2 py-0.5 text-amber-800">
                          inactive
                        </span>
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
