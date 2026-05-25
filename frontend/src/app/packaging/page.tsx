"use client";

import React, { useEffect, useState } from "react";
import {
  Box,
  Building2,
  PackageCheck,
  Ruler,
  Sparkles,
  Weight,
} from "lucide-react";
import {
  orders,
  packaging,
  warehouses,
  type CartonSuggestion,
  type CartonType,
  type Order,
  type OrderPackagingRequirements,
  type PackageMeasurement,
  type Warehouse,
} from "@/lib/api";

export default function PackagingPage() {
  const [warehouseList, setWarehouseList] = useState<Warehouse[]>([]);
  const [selectedWh, setSelectedWh] = useState<string>("");
  const [cartons, setCartons] = useState<CartonType[]>([]);
  const [orderList, setOrderList] = useState<Order[]>([]);
  const [selectedOrder, setSelectedOrder] = useState<string>("");
  const [suggestions, setSuggestions] = useState<CartonSuggestion[]>([]);
  const [requirements, setRequirements] = useState<OrderPackagingRequirements | null>(null);
  const [measurements, setMeasurements] = useState<PackageMeasurement[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function loadMeta() {
    try {
      const [w, c] = await Promise.all([warehouses.list(), packaging.listCartons()]);
      setWarehouseList(w);
      setCartons(c);
      if (w.length && !selectedWh) setSelectedWh(w[0].id);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Load failed");
    }
  }

  async function loadOrders() {
    try {
      setOrderList(await orders.list());
    } catch {
      /* ignore */
    }
  }

  async function loadMeasurements(orderId: string) {
    try {
      setMeasurements(await packaging.measurements(orderId || undefined));
    } catch {
      /* ignore */
    }
  }

  useEffect(() => {
    void loadMeta();
    void loadOrders();
    void loadMeasurements("");
  }, []);

  async function handleSuggest() {
    if (!selectedOrder) return;
    setBusy(true);
    setError(null);
    try {
      const r = await packaging.suggestCarton(selectedOrder);
      setSuggestions(r.suggestions);
      setRequirements(r.requirements);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Suggest failed");
    } finally {
      setBusy(false);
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
          <PackageCheck className="h-6 w-6 text-indigo-600" />
          <h2 className="text-2xl font-semibold">Packaging &amp; dim weight</h2>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Carton suggester" subtitle="for the selected order">
            <div className="mb-3 grid gap-2 sm:grid-cols-[2fr_auto]">
              <select
                value={selectedOrder}
                onChange={(e) => setSelectedOrder(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">Pick an order…</option>
                {orderList.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.order_number} — {o.customer_name}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={handleSuggest}
                disabled={!selectedOrder || busy}
                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-40"
              >
                <Sparkles className="h-3 w-3" /> Suggest
              </button>
            </div>

            {requirements && (
              <div className="mb-3 rounded-lg bg-slate-50 p-3 text-xs">
                <div className="flex items-center gap-3 text-slate-600">
                  <Ruler className="h-3 w-3" /> {requirements.total_volume_cm3.toLocaleString()} cm³
                  <Weight className="h-3 w-3" /> {(requirements.total_weight_g / 1000).toFixed(2)} kg
                </div>
                {requirements.unsized_skus.length > 0 && (
                  <div className="mt-1 text-amber-700">
                    Unsized SKUs (set L/W/H/weight to include them): {requirements.unsized_skus.join(", ")}
                  </div>
                )}
              </div>
            )}

            {suggestions.length === 0 ? (
              <p className="text-sm text-slate-500">
                {selectedOrder ? "No fitting cartons (or none defined)." : "Pick an order and Suggest."}
              </p>
            ) : (
              <ul className="divide-y">
                {suggestions.map((s, i) => (
                  <li key={s.carton_type_id} className="flex items-center justify-between py-3 text-sm">
                    <div>
                      <div className="font-semibold">
                        {i === 0 && <span className="mr-1 text-amber-500">★</span>}
                        <span className="font-mono">{s.code}</span> — {s.name}
                      </div>
                      <div className="text-xs text-slate-500">
                        billable {(s.billable_weight_g / 1000).toFixed(2)} kg · dim {(s.dim_weight_g / 1000).toFixed(2)} kg · {s.reason}
                      </div>
                    </div>
                    <div className="text-right text-xs">
                      <div className="font-semibold">${(s.cost_cents / 100).toFixed(2)}</div>
                      <div className="text-slate-400">cost</div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Carton catalog" subtitle={`${cartons.length}`}>
            {cartons.length === 0 ? (
              <p className="text-sm text-slate-500">No cartons defined.</p>
            ) : (
              <ul className="divide-y">
                {cartons.map((c) => (
                  <li key={c.id} className="flex items-center justify-between py-2 text-sm">
                    <div>
                      <div className="font-mono font-semibold">{c.code}</div>
                      <div className="text-xs text-slate-500">{c.name}</div>
                    </div>
                    <div className="text-right text-xs">
                      <div className="font-mono">
                        {c.length_cm}×{c.width_cm}×{c.height_cm} cm
                      </div>
                      <div className="text-slate-400">≤ {(c.max_weight_g / 1000).toFixed(1)} kg</div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Recent measurements" subtitle={`${measurements.length}`}>
            {measurements.length === 0 ? (
              <p className="text-sm text-slate-500">No measurements yet. POST /packaging/measure to record one.</p>
            ) : (
              <ul className="divide-y">
                {measurements.slice(0, 10).map((m) => (
                  <li key={m.id} className="flex items-center justify-between py-2 text-sm">
                    <div>
                      <div className="font-mono text-xs">
                        {m.length_cm}×{m.width_cm}×{m.height_cm} cm · {(m.actual_weight_g / 1000).toFixed(2)} kg
                      </div>
                      <div className="text-xs text-slate-500">
                        divisor {m.divisor} · dim {(m.dim_weight_g / 1000).toFixed(2)} kg
                      </div>
                    </div>
                    <div className="rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold text-indigo-800">
                      bill {(m.billable_weight_g / 1000).toFixed(2)} kg
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="How dim weight works" subtitle="cheat sheet">
            <div className="space-y-2 text-sm text-slate-700">
              <p>
                Carriers bill on{" "}
                <span className="font-mono">max(actual_weight, dim_weight)</span>.
                Dim weight is{" "}
                <span className="font-mono">L × W × H / divisor</span>.
              </p>
              <p>
                Default divisor here is <span className="font-mono">5000 cm³/kg</span> (DHL/FedEx international). USPS uses 6000.
                US domestic in³/lb is 139.
              </p>
              <div className="rounded-lg bg-slate-50 p-3 text-xs">
                <div className="flex items-center gap-2">
                  <Box className="h-4 w-4 text-indigo-600" />
                  Example: 50×40×30 cm box, 8 kg actual →
                  dim = 60 000 / 5000 = <span className="font-mono">12 kg</span> →
                  billable <span className="font-mono">12 kg</span>.
                </div>
              </div>
            </div>
          </Card>
        </div>
      </section>
    </main>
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
