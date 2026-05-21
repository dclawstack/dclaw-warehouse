"use client";

import React, { useEffect, useState } from "react";
import { Building2, Plus } from "lucide-react";
import { warehouses, type Warehouse } from "@/lib/api";

export default function WarehousesPage() {
  const [list, setList] = useState<Warehouse[]>([]);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  async function refresh() {
    setLoading(true);
    try {
      setList(await warehouses.list());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load warehouses");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await warehouses.create({ code, name });
      setCode("");
      setName("");
      await refresh();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to create warehouse");
    }
  }

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white px-6 py-4 flex items-center gap-3">
        <Building2 className="h-6 w-6 text-indigo-600" />
        <h1 className="text-xl font-bold text-indigo-600">DClaw Warehouse</h1>
      </header>

      <section className="mx-auto max-w-3xl px-6 py-10">
        <h2 className="mb-6 text-2xl font-semibold">Warehouses</h2>

        <form
          onSubmit={handleCreate}
          className="mb-8 rounded-xl border bg-white p-6 shadow-sm grid gap-4 sm:grid-cols-[1fr_2fr_auto]"
        >
          <input
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="Code (e.g. WH-001)"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            required
          />
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Name"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            required
          />
          <button
            type="submit"
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" /> Create
          </button>
        </form>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}

        <div className="rounded-xl border bg-white shadow-sm">
          {loading ? (
            <p className="p-6 text-sm text-slate-500">Loading…</p>
          ) : list.length === 0 ? (
            <p className="p-6 text-sm text-slate-500">No warehouses yet. Create one above.</p>
          ) : (
            <ul className="divide-y">
              {list.map((w) => (
                <li key={w.id} className="flex items-center justify-between px-6 py-4">
                  <div>
                    <div className="text-sm font-semibold">{w.name}</div>
                    <div className="text-xs text-slate-500 font-mono">{w.code}</div>
                  </div>
                  <div className="text-xs text-slate-400">{w.id.slice(0, 8)}…</div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </main>
  );
}
