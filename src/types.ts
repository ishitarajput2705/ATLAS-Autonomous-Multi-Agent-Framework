export type JsonValue = string | number | boolean | null | JsonValue[] | { [key: string]: JsonValue };
export type JsonRecord = Record<string, unknown>;

export interface HealthStatus {
  connected: boolean;
  demoMode: boolean;
  message?: string;
  checkedAt?: string;
}

export interface StreamEvent {
  node: string;
  data: JsonRecord;
  id?: string;
  receivedAt: number;
}

export interface ModelRecord {
  id: string;
  provider: string;
  backend: string;
  loaded: boolean;
  isApi: boolean;
  role: string;
  contextLength?: number;
  costPer1k?: number;
  vramGb?: number;
  avgLatencyMs?: number;
  routingExcluded: boolean;
  capabilities: Record<string, number>;
  raw: JsonRecord;
}

export interface HistoryRecord {
  id: string;
  description: string;
  modelUsed: string;
  confidence?: number;
  passed?: boolean;
  createdAt?: string;
  raw: JsonRecord;
}

export function asRecord(value: unknown): JsonRecord {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as JsonRecord)
    : {};
}

export function asArray(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}

export function asText(value: unknown, fallback = "—"): string {
  if (typeof value === "string" && value.trim()) return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return fallback;
}

export function asNumber(value: unknown): number | undefined {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && value.trim() && Number.isFinite(Number(value))) return Number(value);
  return undefined;
}

export function asBoolean(value: unknown): boolean | undefined {
  if (typeof value === "boolean") return value;
  if (value === "true" || value === 1) return true;
  if (value === "false" || value === 0) return false;
  return undefined;
}

export function displayValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return JSON.stringify(value);
}
