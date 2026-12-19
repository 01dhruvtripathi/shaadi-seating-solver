export type Side = "bride" | "groom" | "both";
export type Diet = "veg" | "jain" | "non_veg";
export type WarmthZone = "warm" | "neutral" | "draughty";
export type FixtureType = "heater" | "door" | "window";
export type Flavor = "comfort" | "family" | "fewest_changes";
export type Scenario = "baseline" | "heater_off";

export type ViolationKind =
  | "capacity"
  | "feud"
  | "elder_draughty"
  | "wheelchair_inaccessible"
  | "wheelchair_over_limit"
  | "minor_without_guardian"
  | "frozen_moved";

export type ConflictActionType =
  | "add_heater"
  | "convert_accessible"
  | "relax_rule"
  | "add_table"
  | "split_feud";

export interface Fixture {
  id: string;
  type: FixtureType;
  x: number;
  y: number;
  weight?: number | null;
  enabled: boolean;
  label: string;
}

export interface Venue {
  name?: string;
  width_m: number;
  height_m: number;
  aisle_x_min: number;
  aisle_x_max: number;
  fixtures: Fixture[];
}

export interface Table {
  id: string;
  x: number;
  y: number;
  capacity: number;
  accessible: boolean;
  near_aisle: boolean;
  warmth: number;
  zone: WarmthZone;
  label: string;
}

export interface Guest {
  id: string;
  name: string;
  family_id: string;
  age: number;
  is_elder?: boolean;
  elder_priority?: number;
  wheelchair?: boolean;
  is_minor?: boolean;
  can_be_guardian?: boolean;
  side?: Side;
  diet?: Diet;
  friend_group?: string | null;
  feud_ids?: string[];
  is_late_rsvp?: boolean;
  frozen?: boolean;
  relation_note?: string;
}

export interface WarmthGrid {
  x_coords: number[];
  y_coords: number[];
  values: number[][];
  min_val: number;
  max_val: number;
}

export interface Violation {
  kind: ViolationKind;
  table_id: string | null;
  guest_ids: string[];
  message: string;
}

export interface CostBreakdown {
  hard_cost: number;
  soft_cost: number;
  total_cost: number;
  family_split: number;
  elder_warmth: number;
  side_imbalance: number;
  diet_split: number;
  friend_split: number;
  move_penalty: number;
}

export interface GuestMove {
  guest_id: string;
  name: string;
  from_table: string | null;
  to_table: string;
  is_new: boolean;
  reason: string;
}

export interface RippleDiff {
  added_guests: string[];
  moved_guests: GuestMove[];
  moved_count: number;
  frozen_moved_count: number;
  frozen_count: number;
}

export interface PlanResult {
  flavor: Flavor;
  flavor_label: string;
  seed: number;
  assignment: Record<string, string>;
  reasons: Record<string, string[]>;
  violations: Violation[];
  hard_violations: number;
  cost: CostBreakdown;
  elapsed_sec: number;
  iterations: number;
  diff?: RippleDiff | null;
}

export interface ConflictItem {
  kind: string;
  message: string;
  required: number;
  available: number;
  deficit: number;
}

export interface ConflictFix {
  id: string;
  title: string;
  description: string;
  impact: string;
  action_type: ConflictActionType;
  params: Record<string, unknown>;
}

export interface ConflictReport {
  feasible: boolean;
  hard_violations: number;
  summary: string;
  conflicts: ConflictItem[];
  fixes: ConflictFix[];
}

export interface EventResponse {
  event_id: string;
  name: string;
  scenario: Scenario;
  venue: Venue;
  tables: Table[];
  guests: Guest[];
  warmth_grid: WarmthGrid | null;
  late_rsvp_demo: Guest[];
  latest_version: number | null;
}

export interface TimingsMeta {
  total_ms?: number | null;
  validate_ms?: number | null;
  solve_ms?: number | null;
  pick_ms?: number | null;
  explain_ms?: number | null;
  persist_ms?: number | null;
  round_trip_ms?: number | null;
  [key: string]: number | null | undefined;
}

export interface AwsMeta {
  region?: string | null;
  mode?: string | null;
  execution_arn?: string | null;
  state_machine_arn?: string | null;
  console_url?: string | null;
  api_request_id?: string | null;
  seeds?: number | null;
  solve_memory_mb?: number | null;
}

export interface SolveResponse {
  event_id: string;
  version: number | null;
  mode?: "solve";
  feasible: boolean;
  best_flavor: Flavor;
  plans: Partial<Record<Flavor, PlanResult>>;
  diff: RippleDiff | null;
  conflict: ConflictReport | null;
  elapsed_sec: number;
  execution_arn?: string | null;
  timings?: TimingsMeta | null;
  aws?: AwsMeta | null;
}

export interface RepairPayload {
  event_id: string;
  base_version?: number | null;
  base_flavor?: Flavor;
  current_assignment?: Record<string, string>;
  new_guests: Guest[];
  frozen_ids: string[];
  move_penalty?: number | null;
  seed?: number | null;
  solve_budget_sec?: number | null;
}

export interface RepairResponse {
  event_id: string;
  version: number | null;
  mode?: "repair";
  feasible: boolean;
  best_flavor: Flavor;
  plans: Partial<Record<Flavor, PlanResult>>;
  diff: RippleDiff | null;
  conflict: ConflictReport | null;
  elapsed_sec: number;
  execution_arn?: string | null;
  timings?: TimingsMeta | null;
  aws?: AwsMeta | null;
}

export interface PlanStateResponse {
  event_id: string;
  name: string;
  scenario: Scenario;
  venue: Venue;
  tables: Table[];
  guests: Guest[];
  warmth_grid: WarmthGrid | null;
  late_rsvp_demo: Guest[];
  version: number | null;
  latest_version: number | null;
  feasible: boolean | null;
  best_flavor: Flavor | null;
  plans: Partial<Record<Flavor, PlanResult>>;
  diff: RippleDiff | null;
  conflict: ConflictReport | null;
  updated_at?: string | null;
  timings?: TimingsMeta | null;
  aws?: AwsMeta | null;
}

export type PlanGetResponse = PlanStateResponse;

export interface OfflineSampleBundle {
  source?: string;
  generated_at?: string;
  name?: string;
  venue: Venue;
  tables: Table[];
  guests: Guest[];
  warmth_grid: WarmthGrid | null;
  late_rsvp_demo: Guest[];
  baseline_plans: Partial<Record<Flavor, PlanResult>>;
  baseline_best_flavor?: Flavor;
  repair_plan?: {
    best_flavor?: Flavor;
    plans?: Partial<Record<Flavor, PlanResult>>;
    diff?: RippleDiff | null;
    elapsed_sec?: number;
    new_guests?: Guest[];
    frozen_ids?: string[];
  } | null;
  heater_off_venue?: Venue;
  heater_off_tables?: Table[];
  heater_off_warmth_grid?: WarmthGrid | null;
  heater_off_conflict?: ConflictReport | null;
  timings?: TimingsMeta | null;
}

export interface LateRsvpSubmitPayload {
  familyName: string;
  newGuests: Guest[];
  autoFreezeElders: boolean;
  movePenalty?: number | null;
}

/* Shared component prop contracts */

export interface FloorPlanProps {
  venue: Venue;
  tables: Table[];
  guests: Guest[];
  warmthGrid: WarmthGrid | null;
  assignment: Record<string, string>;
  selectedGuestId: string | null;
  frozenIds: Set<string>;
  movedGuestIds: Set<string>;
  newGuestIds: Set<string>;
  highlightTableId: string | null;
  searchMatchIds?: Set<string>;
  onSelectGuest: (guestId: string) => void;
  onSelectTable: (tableId: string) => void;
  onMoveGuest?: (guestId: string, targetTableId: string) => void;
  moveModeGuestId?: string | null;
  onHoverTable?: (tableId: string | null) => void;
  onCancelMoveMode?: () => void;
}

export interface WhyHerePanelProps {
  guest: Guest;
  table: Table | null;
  reasons: string[];
  isFrozen: boolean;
  onToggleFreeze: (guestId: string) => void;
  onClose: () => void;
  assignment: Record<string, string>;
  guestsById: Record<string, Guest>;
}

export interface LateRsvpModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: LateRsvpSubmitPayload) => void | Promise<void>;
  lateDemoGuests: Guest[];
  frozenCount: number;
  loading: boolean;
  lang?: "en" | "hi";
  existingGuests?: Guest[];
  tables?: Table[];
  assignment?: Record<string, string>;
  frozenIds?: Set<string>;
}

export interface CreateCustomEventPayload {
  name: string;
  venue?: Venue;
  tables?: Table[];
  guests: Guest[];
  late_rsvp_demo?: Guest[];
}

export interface CreateCustomEventResponse extends EventResponse {
  share_path: string;
  request_id?: string;
}

export interface ConflictPanelProps {
  conflict: ConflictReport;
  onApplyBaseline: () => void;
  scenario: Scenario;
}

export interface RippleDiffPanelProps {
  diff: RippleDiff;
  guestsById: Record<string, Guest>;
  onSelectGuest: (guestId: string) => void;
}
