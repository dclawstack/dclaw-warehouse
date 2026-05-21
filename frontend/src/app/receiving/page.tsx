"use client";

import React, { useEffect, useState } from "react";
import { Building2, PackageCheck, ShieldAlert, Truck, Zap } from "lucide-react";
import { receiving, type PutawayTask, type Receipt } from "@/lib/api";

export default function ReceivingPage() {
  const [receipts, setReceipts] = useState<Receipt[]>([]);
  const [tasks, setTasks] = useState<PutawayTask[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  async function refresh() {
    try {
      const [r, t] = await Promise.all([receiving.listReceipts(), receiving.listTasks()]);
      setReceipts(r);
      setTasks(t);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load");
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function handleGenerate(receiptId: string) {
    setBusyId(receiptId);
    setError(null);
    try {
      await receiving.generateTasks(receiptId);
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to generate tasks");
    } finally {
      setBusyId(null);
    }
  }

  async function handleConfirm(task: PutawayTask) {
    if (!task.suggested_bin_id) return;
    setBusyId(task.id);
    setError(null);
    try {
      await receiving.completeTask(task.id, { assigned_bin_id: task.suggested_bin_id });
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to complete task");
    } finally {
      setBusyId(null);
    }
  }

  async function handleHold(taskId: string) {
    setBusyId(taskId);
    setError(null);
    try {
      await receiving.holdTask(taskId, "Held from receiving UI");
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to hold task");
    } finally {
      setBusyId(null);
    }
  }

  const openReceipts = receipts.filter((r) => r.status !== "closed");
  const pendingTasks = tasks.filter((t) => t.status === "pending");
  const holdTasks = tasks.filter((t) => t.status === "on_hold");
  const completedTasks = tasks.filter((t) => t.status === "complete");

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white px-6 py-4 flex items-center gap-3">
        <Building2 className="h-6 w-6 text-indigo-600" />
        <h1 className="text-xl font-bold text-indigo-600">DClaw Warehouse</h1>
      </header>

      <section className="mx-auto max-w-5xl px-6 py-10">
        <h2 className="mb-6 text-2xl font-semibold">Receiving</h2>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}

        <section className="mb-10">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-slate-600">
            <Truck className="h-4 w-4" /> Open receipts ({openReceipts.length})
          </h3>
          <div className="rounded-xl border bg-white shadow-sm">
            {openReceipts.length === 0 ? (
              <p className="p-6 text-sm text-slate-500">No open receipts.</p>
            ) : (
              <ul className="divide-y">
                {openReceipts.map((r) => (
                  <li key={r.id} className="flex items-center justify-between px-6 py-4">
                    <div>
                      <div className="font-mono text-sm font-semibold">{r.reference}</div>
                      <div className="text-xs text-slate-500">
                        {r.lines.length} line(s) · status {r.status}
                      </div>
                    </div>
                    <button
                      type="button"
                      disabled={busyId === r.id || r.status !== "open"}
                      onClick={() => handleGenerate(r.id)}
                      className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-40"
                    >
                      <Zap className="h-3.5 w-3.5" />
                      Generate tasks
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        <section className="mb-10">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-slate-600">
            <PackageCheck className="h-4 w-4" /> Pending putaway ({pendingTasks.length})
          </h3>
          <div className="rounded-xl border bg-white shadow-sm">
            {pendingTasks.length === 0 ? (
              <p className="p-6 text-sm text-slate-500">No pending putaway tasks.</p>
            ) : (
              <ul className="divide-y">
                {pendingTasks.map((t) => (
                  <li key={t.id} className="flex items-center justify-between px-6 py-4">
                    <div>
                      <div className="text-sm font-semibold">
                        SKU <span className="font-mono">{t.sku_id.slice(0, 8)}…</span> · qty {t.quantity}
                      </div>
                      <div className="mt-0.5 flex items-center gap-2 text-xs text-slate-500">
                        suggested bin {t.suggested_bin_id ? t.suggested_bin_id.slice(0, 8) + "…" : "—"}
                        {t.is_cross_dock && (
                          <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-amber-800">
                            cross-dock
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={busyId === t.id || !t.suggested_bin_id}
                        onClick={() => handleConfirm(t)}
                        className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-40"
                      >
                        Confirm putaway
                      </button>
                      <button
                        type="button"
                        disabled={busyId === t.id}
                        onClick={() => handleHold(t.id)}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                      >
                        Hold
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        {holdTasks.length > 0 && (
          <section className="mb-10">
            <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-amber-700">
              <ShieldAlert className="h-4 w-4" /> On hold ({holdTasks.length})
            </h3>
            <div className="rounded-xl border border-amber-200 bg-amber-50 shadow-sm">
              <ul className="divide-y divide-amber-200">
                {holdTasks.map((t) => (
                  <li key={t.id} className="px-6 py-3 text-sm">
                    <span className="font-mono">{t.sku_id.slice(0, 8)}…</span> · qty {t.quantity}
                    {t.notes && <span className="ml-2 text-xs text-amber-700">— {t.notes}</span>}
                  </li>
                ))}
              </ul>
            </div>
          </section>
        )}

        {completedTasks.length > 0 && (
          <section>
            <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">
              Completed today ({completedTasks.length})
            </h3>
            <div className="rounded-xl border bg-white shadow-sm">
              <ul className="divide-y">
                {completedTasks.slice(0, 5).map((t) => (
                  <li key={t.id} className="px-6 py-3 text-sm text-slate-600">
                    Put <span className="font-mono">{t.sku_id.slice(0, 8)}…</span> (qty {t.quantity}) to bin{" "}
                    <span className="font-mono">
                      {t.assigned_bin_id ? t.assigned_bin_id.slice(0, 8) + "…" : "—"}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </section>
        )}
      </section>
    </main>
  );
}
