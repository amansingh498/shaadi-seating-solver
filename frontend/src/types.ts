export type AgeBand = 'child' | 'adult' | 'senior';

export type RuleType = 'must_separate' | 'must_together' | 'prefer_together' | 'prefer_zone' | 'natural_language';

export interface Guest {
  id: string;
  name: string;
  family_id: string;
  age_band: AgeBand;
  wheelchair: boolean;
  warm_priority: boolean;
  vip: boolean;
  side: string;
}

export interface Table {
  id: string;
  label: string;
  capacity: number;
  x: number;
  y: number;
  zones: string[];
  warmth_score: number;
  vip_score: number;
}

export interface HallMarker {
  id?: string;
  x: number;
  y: number;
  label: string;
}

export interface HallConfig {
  name?: string;
  width: number;
  height: number;
  min_separation_distance: number;
  stage?: HallMarker;
  heaters?: HallMarker[];
  doors?: HallMarker[];
}

export interface Rule {
  id: string;
  type: RuleType;
  guest_ids: string[];
  hard: boolean;
  weight: number;
  zone?: string | null;
  description: string;
}

export interface MovedGuestDiff {
  guest: string;
  name?: string;
  from: string;
  to: string;
}

export interface PlanScore {
  hard_violations: number;
  soft_satisfaction_pct: number;
  warm_priority_score: number;
  moved_count: number;
}

export interface Plan {
  version: number;
  assignments: Record<string, string>;
  score: PlanScore;
  diff: {
    moved: MovedGuestDiff[];
    moved_count: number;
  };
  solveTimeMs?: number;
  solverEngine?: string;
  createdAt?: string;
}

export interface RunStatus {
  runId: string;
  eventId: string;
  mode: 'solve' | 'rsvp';
  status: 'RUNNING' | 'SUCCEEDED' | 'FAILED';
  currentStep: string;
  executionArn?: string;
  planVersion?: number;
  movedCount?: number;
  hardViolations?: number;
  softSatisfactionPct?: number;
  warmPriorityScore?: number;
  solveTimeMs?: number;
  solverEngine?: string;
  reasons?: string[];
  steps?: { state: string; timestamp: string }[];
}

export interface EventData {
  eventId: string;
  name: string;
  hall: HallConfig;
  tables: Table[];
  guests: Guest[];
  rules: Rule[];
  plan: Plan | null;
}

export interface SampleWeddingPayload {
  name: string;
  hall: HallConfig;
  tables: Table[];
  guests: Guest[];
  rules: Rule[];
  late_rsvp_sample: {
    family_name: string;
    family_id: string;
    guests: Guest[];
  };
}
