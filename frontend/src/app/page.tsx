import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Bot,
  Box,
  Building2,
  Github,
  Headphones,
  Layers,
  PackageCheck,
  Radio,
  RotateCcw,
  Route as RouteIcon,
  Sparkles,
  Truck,
  TrendingUp,
  Users,
  Warehouse as WarehouseIcon,
} from "lucide-react";
import { DemoSection } from "@/components/landing/demo-section";

const NAV_LINKS = [
  { href: "#features", label: "Features" },
  { href: "#optimize", label: "Optimize" },
  { href: "#automate", label: "Automate" },
  { href: "#stack", label: "Stack" },
  { href: "#demo", label: "Demo" },
];

const FEATURES_CORE = [
  {
    icon: Sparkles,
    title: "AI Warehouse Copilot",
    body:
      "Floating chat on every page. Pulls a live snapshot of open orders, low stock and in-flight picklists, then answers with up to three concrete next actions. OpenRouter (Kimi K2.5) with local Ollama fallback.",
    href: "/dashboard",
  },
  {
    icon: RouteIcon,
    title: "Intelligent pick routing",
    body:
      "Optimized pick paths over your real bin layout — aisle moves cost 10× shelf moves, and the optimizer escapes greedy traps with multi-start nearest-neighbour + 2-opt. One click to auto-build a picklist from an order with FEFO inventory allocation.",
    href: "/dashboard",
  },
  {
    icon: PackageCheck,
    title: "Receiving & directed putaway",
    body:
      "Scores candidate bins by SKU consolidation, zone fit, capacity headroom and velocity class. Detects cross-dock opportunities automatically — if an open order needs the inbound SKU, it routes to staging instead of storage.",
    href: "/receiving",
  },
  {
    icon: TrendingUp,
    title: "Live inventory dashboard",
    body:
      "Real-time KPI tiles for inbound, outbound, inventory and alerts. Auto-refreshes every 10 s with per-zone fill ratios, top SKUs and low-stock surface. Cycle counts with variance tracking and one-tap apply/dismiss.",
    href: "/dashboard",
  },
];

const FEATURES_OPTIMIZE = [
  {
    icon: Users,
    title: "Labor management",
    body:
      "Productivity leaderboard from completed picks + putaway joined to shift hours. 7-day moving-average demand forecast with required-workers and capacity-gap vs. today's roster. Clock-in / clock-out lifecycle.",
    href: "/labor",
  },
  {
    icon: Layers,
    title: "Slotting optimization",
    body:
      "ABC velocity classification (top 20 / 30 / 50 by pick volume). Suggests moves to put fast SKUs near the pick face and slow SKUs in deep storage. Apply transfers stock between bins; dismiss leaves it alone.",
    href: "/slotting",
  },
  {
    icon: Truck,
    title: "Yard management",
    body:
      "Track trailers, dock doors and appointments. Auto-assign picks the lowest-numbered available dock matching the appointment kind. Lifecycle: scheduled → checked-in → at-dock → departed, with the dock freed on depart.",
    href: "/yard",
  },
  {
    icon: Radio,
    title: "WCS integration",
    body:
      "Hardware-agnostic driver protocol with a logging stub default and ack-loop closure via webhook events. Sortation rules — exact SKU match beats LIKE-pattern fallback. Commands track queued → dispatched → acknowledged.",
    href: "/wcs",
  },
];

const FEATURES_AUTOMATE = [
  {
    icon: Headphones,
    title: "Voice picking",
    body:
      "Hands-free picker workflow in EN / ES / FR / DE. Per-language instruction templates plus a parser that extracts the command, quantity and check digit from transcribed replies, then advances the session through the picklist.",
    href: "/voice",
  },
  {
    icon: Bot,
    title: "Robotics fleet",
    body:
      "AMR / AGV / arm / drone fleet with a weighted allocator — required kind, idle status, battery threshold, shared-aisle bonus. Side-effect-aware completion: move transfers inventory, pick / putaway are one-sided, charge flips status.",
    href: "/robotics",
  },
  {
    icon: Box,
    title: "Dimensional weight",
    body:
      "Industry-standard dim-weight math (cm³ per kg). Suggester aggregates an order's total volume and weight from the catalog, filters cartons that fit, ranks by billable weight then cost.",
    href: "/packaging",
  },
  {
    icon: RotateCcw,
    title: "Returns processing",
    body:
      "Inspect, sort, restock or dispose. Rule-based disposition suggester decides between restock / repair / dispose / donate from the inspector's condition assessment and the customer's reason; apply auto-increments inventory for restocks and tracks the rest as a write-off.",
    href: "/returns",
  },
];

export default function Home() {
  return (
    <main className="min-h-screen bg-white text-slate-900">
      <TopNav />

      {/* ── Hero ─────────────────────────────────────────────────────── */}
      <section className="relative overflow-hidden">
        <div
          className="absolute inset-0 -z-10 opacity-40"
          style={{
            backgroundImage:
              "radial-gradient(circle at 20% 0%, #6366F1 0%, transparent 40%), radial-gradient(circle at 80% 20%, #818CF8 0%, transparent 35%)",
          }}
        />
        <div className="mx-auto max-w-6xl px-6 pb-20 pt-20 lg:pt-28">
          <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white/80 px-3 py-1 text-xs font-semibold text-indigo-700 shadow-sm backdrop-blur">
            <Sparkles className="h-3 w-3" /> DClaw vertical SaaS · Logistics
          </div>
          <h1 className="mt-6 max-w-3xl text-5xl font-bold tracking-tight sm:text-6xl">
            The AI-first warehouse management system.
          </h1>
          <p className="mt-5 max-w-2xl text-lg text-slate-600">
            DClaw Warehouse replaces brittle spreadsheets and seat-licensed
            legacy WMS with a single live operations layer: directed putaway,
            optimized pick routes, voice picking, robotics dispatch, and an AI
            copilot that knows what to do next.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow hover:bg-indigo-700"
            >
              Open the dashboard <ArrowRight className="h-4 w-4" />
            </Link>
            <a
              href="https://github.com/dclawstack/dclaw-warehouse"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Github className="h-4 w-4" />
              View on GitHub
            </a>
          </div>

          <div className="mt-16 grid gap-4 sm:grid-cols-4">
            <Stat label="API endpoints" value="80+" />
            <Stat label="Backend tests" value="121" />
            <Stat label="Migrations" value="10" />
            <Stat label="Features shipped" value="11" />
          </div>
        </div>
      </section>

      {/* ── Demo section (auto-hides if backend disables it) ─────────── */}
      <div id="demo" className="scroll-mt-20">
        <DemoSection />
      </div>

      {/* ── Problem / why ────────────────────────────────────────────── */}
      <section className="mx-auto max-w-6xl px-6 py-24">
        <h2 className="max-w-2xl text-3xl font-bold tracking-tight sm:text-4xl">
          Modern operations need more than a database with a UI on top.
        </h2>
        <div className="mt-10 grid gap-6 lg:grid-cols-3">
          <Pain
            title="Pick routes are guesswork"
            body="Without route optimization, pickers walk 2–3× the necessary distance. We compute shortest paths over your real bin layout with a weighted Manhattan cost model."
          />
          <Pain
            title="Putaway is a free-for-all"
            body="Random bin placement kills throughput. We score every candidate bin by SKU consolidation, zone fit, capacity and velocity class — and detect cross-dock opportunities automatically."
          />
          <Pain
            title="Nobody knows what to do next"
            body="An AI copilot that's wired into your live warehouse state is finally useful. Ask 'what should I look at first?' and get a structured answer with three next actions."
          />
        </div>
      </section>

      {/* ── Feature sections ─────────────────────────────────────────── */}
      <FeatureBlock
        id="features"
        eyebrow="Run the floor"
        title="Everything you need to ship orders today."
        items={FEATURES_CORE}
      />
      <FeatureBlock
        id="optimize"
        eyebrow="Optimize at scale"
        title="Push more throughput from the same square footage."
        items={FEATURES_OPTIMIZE}
        background="bg-slate-50"
      />
      <FeatureBlock
        id="automate"
        eyebrow="Automate the floor"
        title="From hands-free pickers to autonomous fleets."
        items={FEATURES_AUTOMATE}
      />

      {/* ── Stack ────────────────────────────────────────────────────── */}
      <section
        id="stack"
        className="scroll-mt-20 border-y border-slate-200 bg-slate-900 text-slate-100"
      >
        <div className="mx-auto max-w-6xl px-6 py-20">
          <div className="grid gap-12 lg:grid-cols-[1fr_2fr]">
            <div>
              <div className="inline-flex items-center gap-1 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold uppercase tracking-wide">
                Stack
              </div>
              <h2 className="mt-3 text-3xl font-bold">Built on boring infrastructure.</h2>
              <p className="mt-4 text-slate-300">
                Next.js 14 App Router, FastAPI + Pydantic v2 + SQLAlchemy 2.0,
                Postgres 16, Alembic. AI calls go through OpenRouter with a
                local Ollama fallback. No managed magic — clone it, run docker
                compose up, ship.
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
              {[
                "Next.js 14",
                "Tailwind + shadcn",
                "FastAPI",
                "SQLAlchemy 2.0",
                "Postgres 16",
                "Alembic",
                "OpenRouter",
                "Ollama",
                "Docker + Helm",
              ].map((t) => (
                <div
                  key={t}
                  className="rounded-lg border border-white/10 bg-white/5 px-3 py-2 font-mono text-xs"
                >
                  {t}
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* ── Final CTA ────────────────────────────────────────────────── */}
      <section className="mx-auto max-w-4xl px-6 py-24 text-center">
        <h2 className="text-4xl font-bold tracking-tight">Ready to take a tour?</h2>
        <p className="mt-4 text-slate-600">
          Seed the demo dataset above, then explore the live operations
          dashboard. Every screen reads from real endpoints — no mocks, no
          loading shimmer that hides nothing.
        </p>
        <div className="mt-8 flex justify-center gap-3">
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow hover:bg-indigo-700"
          >
            Open the dashboard <ArrowRight className="h-4 w-4" />
          </Link>
          <a
            href="https://github.com/dclawstack/dclaw-warehouse"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-6 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Github className="h-4 w-4" /> dclawstack/dclaw-warehouse
          </a>
        </div>
      </section>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-6 text-xs text-slate-500">
          <div className="flex items-center gap-2">
            <WarehouseIcon className="h-4 w-4 text-indigo-600" />
            <span className="font-semibold text-slate-700">DClaw Warehouse</span>
            <span>·</span>
            <span>part of the DClaw vertical SaaS stack</span>
          </div>
          <a
            href="https://github.com/dclawstack/dclaw-warehouse"
            className="inline-flex items-center gap-1 hover:text-slate-900"
          >
            <Github className="h-3.5 w-3.5" /> dclawstack/dclaw-warehouse
          </a>
        </div>
      </footer>
    </main>
  );
}

function TopNav() {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/80 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-6 py-3">
        <Link href="/" className="flex items-center gap-2">
          <Building2 className="h-5 w-5 text-indigo-600" />
          <span className="text-sm font-bold text-indigo-600">DClaw Warehouse</span>
        </Link>
        <nav className="hidden items-center gap-1 text-xs font-medium md:flex">
          {NAV_LINKS.map((l) => (
            <Link
              key={l.href}
              href={l.href}
              className="rounded-md px-2.5 py-1 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
            >
              {l.label}
            </Link>
          ))}
        </nav>
        <Link
          href="/dashboard"
          className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
        >
          Dashboard <ArrowRight className="h-3 w-3" />
        </Link>
      </div>
    </header>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white/80 p-4 backdrop-blur">
      <div className="text-3xl font-bold text-indigo-600">{value}</div>
      <div className="mt-1 text-xs uppercase tracking-wide text-slate-500">{label}</div>
    </div>
  );
}

function Pain({ title, body }: { title: string; body: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6">
      <div className="mb-2 inline-flex h-8 w-8 items-center justify-center rounded-full bg-indigo-100">
        <Activity className="h-4 w-4 text-indigo-600" />
      </div>
      <h3 className="text-base font-semibold">{title}</h3>
      <p className="mt-2 text-sm text-slate-600">{body}</p>
    </div>
  );
}

function FeatureBlock({
  id,
  eyebrow,
  title,
  items,
  background = "bg-white",
}: {
  id?: string;
  eyebrow: string;
  title: string;
  items: {
    icon: typeof Sparkles;
    title: string;
    body: string;
    href: string;
  }[];
  background?: string;
}) {
  return (
    <section id={id} className={`scroll-mt-20 ${background} border-t border-slate-200`}>
      <div className="mx-auto max-w-6xl px-6 py-24">
        <div className="mb-12 max-w-2xl">
          <div className="inline-flex items-center gap-1 rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-indigo-700">
            {eyebrow}
          </div>
          <h2 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">{title}</h2>
        </div>
        <div className="grid gap-6 md:grid-cols-2">
          {items.map((f) => (
            <Link
              key={f.title}
              href={f.href}
              className="group flex flex-col rounded-2xl border border-slate-200 bg-white p-6 transition hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-lg"
            >
              <div className="mb-3 inline-flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-100">
                <f.icon className="h-5 w-5 text-indigo-600" />
              </div>
              <h3 className="text-lg font-semibold">{f.title}</h3>
              <p className="mt-2 flex-1 text-sm text-slate-600">{f.body}</p>
              <span className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-indigo-700 group-hover:gap-2 transition-all">
                Explore <ArrowRight className="h-3 w-3" />
              </span>
            </Link>
          ))}
        </div>
      </div>
    </section>
  );
}

