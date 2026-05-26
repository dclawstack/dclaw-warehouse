const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

const TOKEN_KEY = "dclaw_warehouse_token";

export const tokenStore = {
  get(): string | null {
    if (typeof window === "undefined") return null;
    return window.localStorage.getItem(TOKEN_KEY);
  },
  set(token: string) {
    if (typeof window === "undefined") return;
    window.localStorage.setItem(TOKEN_KEY, token);
  },
  clear() {
    if (typeof window === "undefined") return;
    window.localStorage.removeItem(TOKEN_KEY);
  },
};

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function fetchJson<T>(path: string, options?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path}`;
  const token = tokenStore.get();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options?.headers as Record<string, string> | undefined),
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const response = await fetch(url, { ...options, headers });
  if (response.status === 204) return undefined as unknown as T;
  if (response.status === 401) {
    tokenStore.clear();
    if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
      window.location.href = `/login?from=${encodeURIComponent(window.location.pathname)}`;
    }
    throw new ApiError("Unauthorized", 401);
  }
  if (!response.ok) {
    const error = await response.text();
    throw new ApiError(`API error ${response.status}: ${error}`, response.status);
  }
  return response.json();
}

export const api = fetchJson;

// ─── Auth ─────────────────────────────────────────────────────────────────
export interface AuthUser {
  id: string;
  email: string;
  name: string;
  role: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export const auth = {
  register: (body: { email: string; password: string; name: string; role?: string }) =>
    api<TokenResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  login: (email: string, password: string) =>
    api<TokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => api<AuthUser>("/api/v1/auth/me"),
};

// ─── Domain types ─────────────────────────────────────────────────────────
export interface Timestamped {
  id: string;
  created_at: string;
  updated_at: string;
}

export interface Warehouse extends Timestamped {
  code: string;
  name: string;
  address: string | null;
}

export interface Zone extends Timestamped {
  warehouse_id: string;
  code: string;
  name: string;
  kind: string;
}

export interface Bin extends Timestamped {
  zone_id: string;
  code: string;
  aisle: string | null;
  rack: string | null;
  shelf: string | null;
  position: string | null;
  capacity_units: number;
}

export interface SKU extends Timestamped {
  code: string;
  name: string;
  description: string | null;
  unit_of_measure: string;
  length_cm: number | null;
  width_cm: number | null;
  height_cm: number | null;
  weight_g: number | null;
  velocity_class: "A" | "B" | "C" | null;
}

export interface Lot extends Timestamped {
  sku_id: string;
  lot_code: string;
  expires_at: string | null;
}

export interface InventoryLevel extends Timestamped {
  sku_id: string;
  bin_id: string;
  lot_id: string | null;
  quantity: number;
}

export interface InventorySummary {
  sku_id: string;
  total_quantity: number;
  bin_count: number;
}

export interface ASNLine extends Timestamped {
  asn_id: string;
  sku_id: string;
  expected_quantity: number;
}

export interface ASN extends Timestamped {
  reference: string;
  supplier_name: string;
  warehouse_id: string;
  expected_at: string | null;
  status: string;
  lines: ASNLine[];
}

export interface ReceiptLine extends Timestamped {
  receipt_id: string;
  sku_id: string;
  lot_id: string | null;
  bin_id: string | null;
  quantity: number;
}

export interface Receipt extends Timestamped {
  reference: string;
  asn_id: string | null;
  warehouse_id: string;
  status: string;
  received_at: string | null;
  lines: ReceiptLine[];
}

export interface OrderLine extends Timestamped {
  order_id: string;
  sku_id: string;
  quantity_ordered: number;
  quantity_picked: number;
}

export interface Order extends Timestamped {
  order_number: string;
  warehouse_id: string;
  customer_name: string;
  customer_address: string | null;
  status: string;
  priority: number;
  lines: OrderLine[];
}

export interface PickListLine extends Timestamped {
  picklist_id: string;
  order_line_id: string | null;
  sku_id: string;
  bin_id: string | null;
  sequence: number;
  quantity: number;
  picked_quantity: number;
}

export interface PickList extends Timestamped {
  reference: string;
  warehouse_id: string;
  order_id: string | null;
  assigned_to: string | null;
  status: string;
  strategy: string;
  lines: PickListLine[];
}

// ─── Helpers ──────────────────────────────────────────────────────────────
export const warehouses = {
  list: () => api<Warehouse[]>("/api/v1/warehouses"),
  get: (id: string) => api<Warehouse>(`/api/v1/warehouses/${id}`),
  create: (body: Pick<Warehouse, "code" | "name"> & { address?: string | null }) =>
    api<Warehouse>("/api/v1/warehouses", { method: "POST", body: JSON.stringify(body) }),
};

export const skus = {
  list: () => api<SKU[]>("/api/v1/skus"),
  create: (body: Pick<SKU, "code" | "name"> & Partial<SKU>) =>
    api<SKU>("/api/v1/skus", { method: "POST", body: JSON.stringify(body) }),
};

export const orders = {
  list: (status?: string) =>
    api<Order[]>(`/api/v1/orders${status ? `?status_filter=${status}` : ""}`),
  get: (id: string) => api<Order>(`/api/v1/orders/${id}`),
};

// ─── Copilot ──────────────────────────────────────────────────────────────
export interface CopilotSuggestion {
  title: string;
  rationale: string;
}

export interface CopilotChatResponse {
  answer: string;
  suggestions: CopilotSuggestion[];
  provider: string;
  model: string;
}

export interface CopilotContext {
  warehouse_count: number;
  open_orders: number;
  in_progress_picklists: number;
  pending_asns: number;
  low_stock_skus: { code: string; total_quantity: number }[];
  sample_open_orders: { order_number: string; status: string; priority: number }[];
  sample_pending_asns: { reference: string; supplier_name: string }[];
}

export const copilot = {
  chat: (message: string) =>
    api<CopilotChatResponse>("/api/v1/copilot/chat", {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
  context: () => api<CopilotContext>("/api/v1/copilot/context"),
};

// ─── Picking routes ───────────────────────────────────────────────────────
export interface RouteStop {
  sequence: number;
  line_id: string;
  sku_id: string;
  bin_id: string | null;
  bin_code: string | null;
  aisle: string | null;
  rack: string | null;
  shelf: string | null;
  quantity: number;
}

export interface PickRoute {
  picklist_id: string;
  total_distance: number;
  seed_distance: number;
  distance_saved: number;
  iterations: number;
  stops: RouteStop[];
}

export interface UnfulfilledLine {
  order_line_id: string;
  missing_quantity: number;
}

export interface PickListFromOrderResponse {
  picklist: PickList;
  route: PickRoute;
  unfulfilled: UnfulfilledLine[];
}

// ─── Receiving + Putaway ──────────────────────────────────────────────────
export interface PutawayTask extends Timestamped {
  receipt_line_id: string;
  sku_id: string;
  lot_id: string | null;
  suggested_bin_id: string | null;
  assigned_bin_id: string | null;
  quantity: number;
  status: string;
  assigned_to: string | null;
  is_cross_dock: boolean;
  is_on_hold: boolean;
  notes: string | null;
}

export interface BinSuggestion {
  bin_id: string;
  bin_code: string;
  zone_kind: string;
  aisle_num: number;
  capacity_units: number;
  current_load: number;
  has_same_sku: boolean;
  score: number;
}

export const receiving = {
  listReceipts: () => api<Receipt[]>("/api/v1/receipts"),
  generateTasks: (receiptId: string, holdLineIds: string[] = []) =>
    api<PutawayTask[]>(`/api/v1/receipts/${receiptId}/generate-tasks`, {
      method: "POST",
      body: JSON.stringify({ hold_line_ids: holdLineIds }),
    }),
  listTasks: (statusFilter?: string) => {
    const q = statusFilter ? `?status_filter=${encodeURIComponent(statusFilter)}` : "";
    return api<PutawayTask[]>(`/api/v1/putaway-tasks${q}`);
  },
  completeTask: (taskId: string, body: { assigned_bin_id: string; notes?: string }) =>
    api<PutawayTask>(`/api/v1/putaway-tasks/${taskId}/complete`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  holdTask: (taskId: string, notes?: string) =>
    api<PutawayTask>(`/api/v1/putaway-tasks/${taskId}/hold`, {
      method: "POST",
      body: JSON.stringify({ notes }),
    }),
  suggestBin: (body: {
    warehouse_id: string;
    sku_id: string;
    quantity: number;
    cross_dock?: boolean;
  }) =>
    api<BinSuggestion[]>("/api/v1/receiving/suggest-bin", {
      method: "POST",
      body: JSON.stringify(body),
    }),
};

export const picking = {
  list: () => api<PickList[]>("/api/v1/picklists"),
  get: (id: string) => api<PickList>(`/api/v1/picklists/${id}`),
  route: (id: string) => api<PickRoute>(`/api/v1/picklists/${id}/route`),
  optimize: (id: string) =>
    api<PickRoute>(`/api/v1/picklists/${id}/optimize`, { method: "POST" }),
  fromOrder: (orderId: string, body: { reference: string; assigned_to?: string; strategy?: string }) =>
    api<PickListFromOrderResponse>(`/api/v1/picklists/from-order/${orderId}`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
};

// ─── Dashboard ────────────────────────────────────────────────────────────
export interface InboundMetrics {
  open_asns: number;
  open_asn_units: number;
  open_receipts: number;
  pending_putaway_tasks: number;
  pending_putaway_units: number;
  cross_dock_tasks: number;
}

export interface OutboundMetrics {
  open_orders: number;
  open_order_units: number;
  in_progress_picklists: number;
  open_picks: number;
}

export interface InventoryMetrics {
  total_skus: number;
  skus_in_stock: number;
  total_units_on_hand: number;
  low_stock_skus: number;
  low_stock_examples: { code: string; total_quantity: number }[];
  top_skus: { code: string; total_quantity: number }[];
}

export interface ZoneFill {
  zone_id: string;
  zone_code: string;
  zone_kind: string;
  bin_count: number;
  total_capacity: number;
  total_load: number;
  fill_ratio: number;
}

export interface DashboardAlerts {
  on_hold_putaway_tasks: number;
  cross_dock_open: number;
  near_empty_bins: number;
}

export interface DashboardSnapshot {
  warehouse_id: string | null;
  warehouse_count: number;
  inbound: InboundMetrics;
  outbound: OutboundMetrics;
  inventory: InventoryMetrics;
  zones: ZoneFill[];
  alerts: DashboardAlerts;
}

export interface CycleCount extends Timestamped {
  warehouse_id: string;
  bin_id: string;
  sku_id: string;
  lot_id: string | null;
  expected_quantity: number;
  counted_quantity: number;
  variance: number;
  status: string;
  counted_by: string | null;
  notes: string | null;
}

export const inventory = {
  list: (params: { sku_id?: string; bin_id?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.sku_id) q.set("sku_id", params.sku_id);
    if (params.bin_id) q.set("bin_id", params.bin_id);
    const qs = q.toString();
    return api<InventoryLevel[]>(`/api/v1/inventory${qs ? `?${qs}` : ""}`);
  },
  summary: (skuId: string) => api<InventorySummary>(`/api/v1/inventory/summary/${skuId}`),
  adjust: (body: { sku_id: string; bin_id: string; lot_id?: string | null; quantity_delta: number }) =>
    api<InventoryLevel>("/api/v1/inventory/adjust", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  dashboard: (warehouseId?: string) =>
    api<DashboardSnapshot>(
      `/api/v1/inventory/dashboard${warehouseId ? `?warehouse_id=${warehouseId}` : ""}`,
    ),
};

// ─── Labor ────────────────────────────────────────────────────────────────
export interface Worker extends Timestamped {
  code: string;
  name: string;
  role: string;
  hire_date: string | null;
  hourly_rate_cents: number | null;
  is_active: boolean;
}

export interface Shift extends Timestamped {
  worker_id: string;
  warehouse_id: string;
  role: string;
  scheduled_start: string;
  scheduled_end: string;
  actual_start: string | null;
  actual_end: string | null;
  status: string;
  notes: string | null;
}

export interface WorkerProductivity {
  worker_id: string;
  code: string;
  name: string;
  role: string;
  picks_completed: number;
  units_picked: number;
  putaway_completed: number;
  units_put_away: number;
  shift_hours: number;
  units_per_hour: number;
}

export interface LaborForecast {
  lookback_days: number;
  days_with_data: number;
  avg_daily_units: number;
  forecast_next_day_units: number;
  target_picks_per_worker_per_day: number;
  required_workers: number;
  scheduled_workers_today: number;
  capacity_gap: number;
}

export const labor = {
  listWorkers: (active?: boolean) =>
    api<Worker[]>(`/api/v1/workers${active === undefined ? "" : `?active=${active}`}`),
  createWorker: (body: { code: string; name: string; role?: string }) =>
    api<Worker>("/api/v1/workers", { method: "POST", body: JSON.stringify(body) }),
  listShifts: (params: { worker_id?: string; warehouse_id?: string; status_filter?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.worker_id) q.set("worker_id", params.worker_id);
    if (params.warehouse_id) q.set("warehouse_id", params.warehouse_id);
    if (params.status_filter) q.set("status_filter", params.status_filter);
    const qs = q.toString();
    return api<Shift[]>(`/api/v1/shifts${qs ? `?${qs}` : ""}`);
  },
  createShift: (body: {
    worker_id: string;
    warehouse_id: string;
    scheduled_start: string;
    scheduled_end: string;
    role?: string;
  }) => api<Shift>("/api/v1/shifts", { method: "POST", body: JSON.stringify(body) }),
  clockIn: (id: string) =>
    api<Shift>(`/api/v1/shifts/${id}/clock-in`, { method: "POST", body: JSON.stringify({}) }),
  clockOut: (id: string) =>
    api<Shift>(`/api/v1/shifts/${id}/clock-out`, { method: "POST", body: JSON.stringify({}) }),
  leaderboard: (days = 7) =>
    api<WorkerProductivity[]>(`/api/v1/labor/leaderboard?days=${days}`),
  forecast: (warehouseId?: string) =>
    api<LaborForecast>(
      `/api/v1/labor/forecast${warehouseId ? `?warehouse_id=${warehouseId}` : ""}`,
    ),
};

// ─── Slotting ─────────────────────────────────────────────────────────────
export interface ABCResult {
  total_skus: number;
  skus_classified: number;
  a_count: number;
  b_count: number;
  c_count: number;
  lookback_days: number;
}

export interface ABCDistribution {
  a_count: number;
  b_count: number;
  c_count: number;
  unclassified: number;
}

export interface SlottingMove extends Timestamped {
  warehouse_id: string;
  sku_id: string;
  source_bin_id: string;
  target_bin_id: string;
  quantity: number;
  status: string;
  reason: string | null;
  score: number;
  applied_at: string | null;
}

export const slotting = {
  analyze: (lookbackDays = 30) =>
    api<ABCResult>("/api/v1/slotting/analyze", {
      method: "POST",
      body: JSON.stringify({ lookback_days: lookbackDays }),
    }),
  distribution: () => api<ABCDistribution>("/api/v1/slotting/distribution"),
  suggest: (warehouseId: string, limit = 50) =>
    api<SlottingMove[]>(
      `/api/v1/slotting/suggest?warehouse_id=${warehouseId}&limit=${limit}`,
      { method: "POST" },
    ),
  listMoves: (params: { warehouse_id?: string; status_filter?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.warehouse_id) q.set("warehouse_id", params.warehouse_id);
    if (params.status_filter) q.set("status_filter", params.status_filter);
    const qs = q.toString();
    return api<SlottingMove[]>(`/api/v1/slotting/moves${qs ? `?${qs}` : ""}`);
  },
  applyMove: (id: string) =>
    api<SlottingMove>(`/api/v1/slotting/moves/${id}/apply`, { method: "POST" }),
  dismissMove: (id: string) =>
    api<SlottingMove>(`/api/v1/slotting/moves/${id}/dismiss`, { method: "POST" }),
};

// ─── Yard ─────────────────────────────────────────────────────────────────
export interface DockDoor extends Timestamped {
  warehouse_id: string;
  number: string;
  kind: string;
  status: string;
}

export interface Trailer extends Timestamped {
  license_plate: string;
  carrier: string | null;
  kind: string;
}

export interface Appointment extends Timestamped {
  trailer_id: string;
  warehouse_id: string;
  dock_door_id: string | null;
  kind: string;
  asn_id: string | null;
  order_id: string | null;
  scheduled_at: string;
  priority: number;
  status: string;
  checked_in_at: string | null;
  docked_at: string | null;
  departed_at: string | null;
  notes: string | null;
}

export interface YardSnapshot {
  warehouse_id: string | null;
  dock_doors: DockDoor[];
  docks_available: number;
  docks_occupied: number;
  trailers_in_yard: number;
  upcoming_today: number;
  appointments_today: Appointment[];
}

export const yard = {
  listDocks: (warehouseId?: string) =>
    api<DockDoor[]>(
      `/api/v1/dock-doors${warehouseId ? `?warehouse_id=${warehouseId}` : ""}`,
    ),
  createDock: (body: { warehouse_id: string; number: string; kind?: string }) =>
    api<DockDoor>("/api/v1/dock-doors", { method: "POST", body: JSON.stringify(body) }),
  listTrailers: () => api<Trailer[]>("/api/v1/trailers"),
  createTrailer: (body: { license_plate: string; carrier?: string; kind?: string }) =>
    api<Trailer>("/api/v1/trailers", { method: "POST", body: JSON.stringify(body) }),
  listAppointments: (params: { warehouse_id?: string; status_filter?: string } = {}) => {
    const q = new URLSearchParams();
    if (params.warehouse_id) q.set("warehouse_id", params.warehouse_id);
    if (params.status_filter) q.set("status_filter", params.status_filter);
    const qs = q.toString();
    return api<Appointment[]>(`/api/v1/appointments${qs ? `?${qs}` : ""}`);
  },
  createAppointment: (body: {
    trailer_id: string;
    warehouse_id: string;
    kind: "inbound" | "outbound";
    scheduled_at: string;
    asn_id?: string;
    order_id?: string;
    priority?: number;
  }) => api<Appointment>("/api/v1/appointments", { method: "POST", body: JSON.stringify(body) }),
  checkIn: (id: string) =>
    api<Appointment>(`/api/v1/appointments/${id}/check-in`, { method: "POST" }),
  assignDock: (id: string, dockDoorId?: string) =>
    api<Appointment>(`/api/v1/appointments/${id}/assign-dock`, {
      method: "POST",
      body: JSON.stringify(dockDoorId ? { dock_door_id: dockDoorId } : {}),
    }),
  depart: (id: string) =>
    api<Appointment>(`/api/v1/appointments/${id}/depart`, { method: "POST" }),
  status: (warehouseId?: string) =>
    api<YardSnapshot>(
      `/api/v1/yard/status${warehouseId ? `?warehouse_id=${warehouseId}` : ""}`,
    ),
};

// ─── WCS ──────────────────────────────────────────────────────────────────
export interface WCSDevice extends Timestamped {
  warehouse_id: string;
  code: string;
  kind: string;
  status: string;
  address: string | null;
  lanes_count: number;
}

export interface WCSCommand extends Timestamped {
  device_id: string;
  kind: string;
  payload: Record<string, unknown>;
  status: string;
  dispatched_at: string | null;
  acknowledged_at: string | null;
  error: string | null;
}

export interface WCSEvent extends Timestamped {
  device_id: string;
  kind: string;
  payload: Record<string, unknown>;
  occurred_at: string;
}

export interface SortationRule extends Timestamped {
  device_id: string;
  sku_id: string | null;
  sku_code_pattern: string | null;
  lane: number;
  priority: number;
}

export const wcs = {
  listDevices: (warehouseId?: string) =>
    api<WCSDevice[]>(
      `/api/v1/wcs/devices${warehouseId ? `?warehouse_id=${warehouseId}` : ""}`,
    ),
  createDevice: (body: {
    warehouse_id: string;
    code: string;
    kind: string;
    address?: string;
    lanes_count?: number;
  }) => api<WCSDevice>("/api/v1/wcs/devices", { method: "POST", body: JSON.stringify(body) }),
  queueCommand: (body: { device_id: string; kind: string; payload?: Record<string, unknown> }) =>
    api<WCSCommand>("/api/v1/wcs/commands", { method: "POST", body: JSON.stringify(body) }),
  listCommands: (deviceId?: string, limit = 50) => {
    const q = new URLSearchParams({ limit: String(limit) });
    if (deviceId) q.set("device_id", deviceId);
    return api<WCSCommand[]>(`/api/v1/wcs/commands?${q.toString()}`);
  },
  ack: (id: string, success = true) =>
    api<WCSCommand>(`/api/v1/wcs/commands/${id}/ack`, {
      method: "POST",
      body: JSON.stringify({ success }),
    }),
  listEvents: (deviceId?: string, limit = 100) => {
    const q = new URLSearchParams({ limit: String(limit) });
    if (deviceId) q.set("device_id", deviceId);
    return api<WCSEvent[]>(`/api/v1/wcs/events?${q.toString()}`);
  },
  listRules: (deviceId?: string) =>
    api<SortationRule[]>(
      `/api/v1/wcs/sortation-rules${deviceId ? `?device_id=${deviceId}` : ""}`,
    ),
  createRule: (body: {
    device_id: string;
    lane: number;
    priority?: number;
    sku_id?: string;
    sku_code_pattern?: string;
  }) =>
    api<SortationRule>("/api/v1/wcs/sortation-rules", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  sort: (body: { device_id: string; sku_id: string }) =>
    api<{ device_id: string; sku_id: string; lane: number | null }>("/api/v1/wcs/sort", {
      method: "POST",
      body: JSON.stringify(body),
    }),
};

// ─── Voice picking ────────────────────────────────────────────────────────
export interface VoiceSession extends Timestamped {
  worker_code: string;
  picklist_id: string;
  language: string;
  current_line_index: number;
  status: string;
  ended_at: string | null;
}

export interface VoiceInstruction {
  session_id: string;
  line_index: number;
  picklist_line_id: string | null;
  instruction_text: string;
  expected_check_digit: string | null;
  expected_quantity: number;
  has_next: boolean;
}

export interface VoiceTurn extends Timestamped {
  session_id: string;
  picklist_line_id: string | null;
  instruction_text: string;
  expected_check_digit: string | null;
  expected_quantity: number;
  picker_said: string | null;
  parsed_command: string | null;
  parsed_quantity: number | null;
  parsed_check_digit: string | null;
  accepted: boolean;
  rejection_reason: string | null;
  responded_at: string | null;
}

export interface VoiceRespondResult {
  turn: VoiceTurn;
  next: VoiceInstruction | null;
}

export const voice = {
  listSessions: (workerCode?: string) =>
    api<VoiceSession[]>(
      `/api/v1/voice/sessions${workerCode ? `?worker_code=${encodeURIComponent(workerCode)}` : ""}`,
    ),
  start: (body: { worker_code: string; picklist_id: string; language?: string }) =>
    api<VoiceSession>("/api/v1/voice/sessions", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  next: (id: string) => api<VoiceInstruction>(`/api/v1/voice/sessions/${id}/next`),
  respond: (id: string, pickerSaid: string) =>
    api<VoiceRespondResult>(`/api/v1/voice/sessions/${id}/respond`, {
      method: "POST",
      body: JSON.stringify({ picker_said: pickerSaid }),
    }),
  end: (id: string) =>
    api<VoiceSession>(`/api/v1/voice/sessions/${id}/end`, { method: "POST" }),
  turns: (id: string) => api<VoiceTurn[]>(`/api/v1/voice/sessions/${id}/turns`),
};

// ─── Robotics ─────────────────────────────────────────────────────────────
export interface Robot extends Timestamped {
  warehouse_id: string;
  code: string;
  kind: string;
  status: string;
  battery_pct: number;
  payload_capacity_kg: number;
  current_bin_id: string | null;
  last_seen_at: string | null;
}

export interface RobotTask extends Timestamped {
  warehouse_id: string;
  kind: string;
  source_bin_id: string | null;
  destination_bin_id: string | null;
  sku_id: string | null;
  quantity: number;
  priority: number;
  required_kind: string | null;
  assigned_robot_id: string | null;
  status: string;
  error: string | null;
  dispatched_at: string | null;
  completed_at: string | null;
}

export interface FleetSnapshot {
  warehouse_id: string | null;
  robots: Robot[];
  by_status: Record<string, number>;
  avg_battery_pct: number;
  queued_tasks: number;
  in_flight_tasks: number;
  completed_today: number;
}

export const robotics = {
  listRobots: (warehouseId?: string) =>
    api<Robot[]>(
      `/api/v1/robots${warehouseId ? `?warehouse_id=${warehouseId}` : ""}`,
    ),
  createRobot: (body: {
    warehouse_id: string;
    code: string;
    kind: string;
    payload_capacity_kg?: number;
  }) => api<Robot>("/api/v1/robots", { method: "POST", body: JSON.stringify(body) }),
  telemetry: (
    id: string,
    body: { battery_pct?: number; status?: string; current_bin_id?: string },
  ) =>
    api<Robot>(`/api/v1/robots/${id}/telemetry`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listTasks: (warehouseId?: string, limit = 100) => {
    const q = new URLSearchParams({ limit: String(limit) });
    if (warehouseId) q.set("warehouse_id", warehouseId);
    return api<RobotTask[]>(`/api/v1/robot-tasks?${q.toString()}`);
  },
  createTask: (body: {
    warehouse_id: string;
    kind: "move" | "pick" | "putaway" | "charge";
    source_bin_id?: string;
    destination_bin_id?: string;
    sku_id?: string;
    quantity?: number;
    priority?: number;
    required_kind?: string;
  }) =>
    api<RobotTask>("/api/v1/robot-tasks", { method: "POST", body: JSON.stringify(body) }),
  ack: (id: string, success = true, error?: string) =>
    api<RobotTask>(`/api/v1/robot-tasks/${id}/ack`, {
      method: "POST",
      body: JSON.stringify({ success, error }),
    }),
  fleet: (warehouseId?: string) =>
    api<FleetSnapshot>(
      `/api/v1/robotics/fleet${warehouseId ? `?warehouse_id=${warehouseId}` : ""}`,
    ),
};

// ─── Packaging / dim weight ──────────────────────────────────────────────
export interface CartonType extends Timestamped {
  code: string;
  name: string;
  length_cm: number;
  width_cm: number;
  height_cm: number;
  max_weight_g: number;
  cost_cents: number;
  is_active: boolean;
}

export interface PackageMeasurement extends Timestamped {
  warehouse_id: string;
  order_id: string | null;
  carton_type_id: string | null;
  length_cm: number;
  width_cm: number;
  height_cm: number;
  actual_weight_g: number;
  divisor: number;
  dim_weight_g: number;
  billable_weight_g: number;
  captured_by: string | null;
}

export interface CartonSuggestion {
  carton_type_id: string;
  code: string;
  name: string;
  internal_volume_cm3: number;
  max_weight_g: number;
  dim_weight_g: number;
  billable_weight_g: number;
  cost_cents: number;
  reason: string;
}

export interface OrderPackagingRequirements {
  total_volume_cm3: number;
  total_weight_g: number;
  line_count: number;
  unsized_skus: string[];
}

export interface SuggestCartonResponse {
  requirements: OrderPackagingRequirements;
  suggestions: CartonSuggestion[];
}

export const packaging = {
  listCartons: (active?: boolean) =>
    api<CartonType[]>(
      `/api/v1/carton-types${active === undefined ? "" : `?active=${active}`}`,
    ),
  createCarton: (body: {
    code: string;
    name: string;
    length_cm: number;
    width_cm: number;
    height_cm: number;
    max_weight_g: number;
    cost_cents?: number;
  }) =>
    api<CartonType>("/api/v1/carton-types", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  measure: (body: {
    warehouse_id: string;
    order_id?: string;
    carton_type_id?: string;
    length_cm: number;
    width_cm: number;
    height_cm: number;
    actual_weight_g: number;
    divisor?: number;
  }) =>
    api<PackageMeasurement>("/api/v1/packaging/measure", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  measurements: (orderId?: string) =>
    api<PackageMeasurement[]>(
      `/api/v1/packaging/measurements${orderId ? `?order_id=${orderId}` : ""}`,
    ),
  suggestCarton: (orderId: string, divisor = 5000) =>
    api<SuggestCartonResponse>(
      `/api/v1/packaging/suggest-carton?order_id=${orderId}&divisor=${divisor}`,
      { method: "POST" },
    ),
};

// ─── Demo / landing seed ──────────────────────────────────────────────────
export interface DemoCredentials {
  email: string;
  password: string;
  name: string;
  role: string;
}

export interface DemoStatus {
  enabled: boolean;
  seeded: boolean;
  warehouse_id: string | null;
  counts: {
    skus?: number;
    orders?: number;
    workers?: number;
    picklists?: number;
    returns?: number;
  };
  credentials: DemoCredentials | null;
}

export const demo = {
  status: () => api<DemoStatus>("/api/v1/demo/status"),
  seed: () => api<DemoStatus>("/api/v1/demo/seed", { method: "POST" }),
  reset: () => api<DemoStatus>("/api/v1/demo/reset", { method: "DELETE" }),
};

// ─── Returns ──────────────────────────────────────────────────────────────
export interface ReturnLine extends Timestamped {
  return_id: string;
  order_line_id: string | null;
  sku_id: string;
  quantity: number;
  return_reason: string;
  condition_reported: string | null;
  condition_assessed: string | null;
  disposition: string | null;
  restock_bin_id: string | null;
  notes: string | null;
  applied_at: string | null;
}

export interface ReturnDoc extends Timestamped {
  reference: string;
  warehouse_id: string;
  order_id: string | null;
  customer_name: string | null;
  customer_notes: string | null;
  status: string;
  applied_at: string | null;
  lines: ReturnLine[];
}

export interface ReturnsStats {
  total_lines: number;
  total_units: number;
  by_disposition: Record<string, number>;
  restock_units: number;
  restock_rate: number;
  top_reasons: { reason: string; count: number }[];
}

export const returns = {
  list: (statusFilter?: string) =>
    api<ReturnDoc[]>(
      `/api/v1/returns${statusFilter ? `?status_filter=${statusFilter}` : ""}`,
    ),
  get: (id: string) => api<ReturnDoc>(`/api/v1/returns/${id}`),
  create: (body: {
    reference: string;
    warehouse_id: string;
    order_id?: string;
    customer_name?: string;
    customer_notes?: string;
    lines: {
      sku_id: string;
      quantity: number;
      return_reason?: string;
      condition_reported?: string;
    }[];
  }) =>
    api<ReturnDoc>("/api/v1/returns", { method: "POST", body: JSON.stringify(body) }),
  inspect: (
    id: string,
    lines: {
      line_id: string;
      condition_assessed: string;
      disposition?: string;
      restock_bin_id?: string;
      notes?: string;
    }[],
  ) =>
    api<ReturnDoc>(`/api/v1/returns/${id}/inspect`, {
      method: "POST",
      body: JSON.stringify({ lines }),
    }),
  apply: (id: string) =>
    api<{
      return_id: string;
      status: string;
      restocked_units: number;
      lines_skipped: number;
    }>(`/api/v1/returns/${id}/apply`, { method: "POST" }),
  suggestDisposition: (condition: string | null, reason: string) =>
    api<{ disposition: string }>("/api/v1/returns/suggest-disposition", {
      method: "POST",
      body: JSON.stringify({ condition, reason }),
    }),
  stats: (warehouseId?: string) =>
    api<ReturnsStats>(
      `/api/v1/returns/stats/summary${warehouseId ? `?warehouse_id=${warehouseId}` : ""}`,
    ),
};

export const cycleCounts = {
  list: (statusFilter?: string) =>
    api<CycleCount[]>(
      `/api/v1/cycle-counts${statusFilter ? `?status_filter=${statusFilter}` : ""}`,
    ),
  record: (body: {
    warehouse_id: string;
    bin_id: string;
    sku_id: string;
    lot_id?: string | null;
    counted_quantity: number;
    counted_by?: string;
    notes?: string;
  }) =>
    api<CycleCount>("/api/v1/cycle-counts", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  apply: (id: string) =>
    api<CycleCount>(`/api/v1/cycle-counts/${id}/apply`, { method: "POST" }),
  dismiss: (id: string) =>
    api<CycleCount>(`/api/v1/cycle-counts/${id}/dismiss`, { method: "POST" }),
};
