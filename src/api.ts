import { DEMO_CONFIG, DEMO_HISTORY, DEMO_MODELS, DEMO_STATS, runDemoQuery } from "./demo";
import type { HealthStatus, HistoryRecord, JsonRecord, ModelRecord, StreamEvent } from "./types";
import { asArray, asNumber, asRecord, asText } from "./types";

async function readJson(path: string, signal?: AbortSignal): Promise<unknown> {
  const response = await fetch(path, { signal, headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(`Request failed (${response.status}) for ${path}`);
  return response.json();
}

export async function getHealth(signal?: AbortSignal): Promise<HealthStatus> {
  try {
    const data = asRecord(await readJson("/api/health", signal));
    return {
      connected: data.connected === true,
      demoMode: data.demoMode === true,
      message: typeof data.message === "string" ? data.message : undefined,
      checkedAt: typeof data.checkedAt === "string" ? data.checkedAt : undefined,
    };
  } catch (error) {
    return { connected: false, demoMode: false, message: error instanceof Error ? error.message : "Health check failed" };
  }
}

function firstPresent(record: JsonRecord, keys: string[]): unknown {
  for (const key of keys) if (record[key] !== undefined && record[key] !== null) return record[key];
  return undefined;
}

function toCapabilities(value: unknown): Record<string, number> {
  const record = asRecord(value);
  return Object.fromEntries(Object.entries(record).flatMap(([key, raw]) => {
    const score = asNumber(raw);
    return score === undefined ? [] : [[key, score]];
  }));
}

function normalizeModel(value: unknown, index: number): ModelRecord {
  const row = asRecord(value);
  const capabilities = firstPresent(row, ["capabilities", "capability_scores", "scores"]);
  return {
    id: asText(firstPresent(row, ["id", "model", "name"]), `model-${index + 1}`),
    provider: asText(firstPresent(row, ["provider", "provider_name"]), "Unknown provider"),
    backend: asText(firstPresent(row, ["backend", "runtime"]), "—"),
    loaded: firstPresent(row, ["loaded", "is_loaded"]) === true,
    isApi: firstPresent(row, ["is_api", "isApi"]) === true,
    role: asText(firstPresent(row, ["role_hint", "role"]), "—"),
    contextLength: asNumber(firstPresent(row, ["context_length", "contextLength"])),
    costPer1k: asNumber(firstPresent(row, ["cost_per_1k_tokens", "cost_per_1k", "costPer1k"])),
    vramGb: asNumber(firstPresent(row, ["vram_gb", "vramGb"])),
    avgLatencyMs: asNumber(firstPresent(row, ["avg_latency_ms", "avgLatencyMs"])),
    routingExcluded: firstPresent(row, ["routing_excluded", "routingExcluded"]) === true,
    capabilities: toCapabilities(capabilities),
    raw: row,
  };
}

function extractArray(value: unknown, keys: string[]): unknown[] {
  if (Array.isArray(value)) return value;
  const record = asRecord(value);
  for (const key of keys) if (Array.isArray(record[key])) return record[key] as unknown[];
  return [];
}

export async function loadModels(demoMode: boolean, signal?: AbortSignal): Promise<ModelRecord[]> {
  if (demoMode) return DEMO_MODELS;
  const data = await readJson("/api/models", signal);
  return extractArray(data, ["models", "items", "data"]).map(normalizeModel);
}

function normalizeHistory(value: unknown, index: number): HistoryRecord {
  const row = asRecord(value);
  return {
    id: asText(firstPresent(row, ["id", "task_id", "run_id"]), `record-${index + 1}`),
    description: asText(firstPresent(row, ["description", "prompt", "objective", "user_query"]), "No description provided"),
    modelUsed: asText(firstPresent(row, ["model_used", "model", "selected_model"]), "—"),
    confidence: asNumber(firstPresent(row, ["confidence", "score"])),
    passed: typeof firstPresent(row, ["passed", "success"]) === "boolean" ? firstPresent(row, ["passed", "success"]) as boolean : undefined,
    createdAt: typeof firstPresent(row, ["created_at", "timestamp", "createdAt"]) === "string" ? String(firstPresent(row, ["created_at", "timestamp", "createdAt"])) : undefined,
    raw: row,
  };
}

export async function loadHistory(limit: number, demoMode: boolean, signal?: AbortSignal): Promise<HistoryRecord[]> {
  if (demoMode) return DEMO_HISTORY.slice(0, limit);
  const data = await readJson(`/api/history?limit=${encodeURIComponent(limit)}`, signal);
  return extractArray(data, ["history", "items", "records", "tasks", "data"]).map(normalizeHistory);
}

export async function loadMemoryStats(demoMode: boolean, signal?: AbortSignal): Promise<JsonRecord> {
  if (demoMode) return DEMO_STATS;
  return asRecord(await readJson("/api/memory/stats", signal));
}

export async function loadConfig(demoMode: boolean, signal?: AbortSignal): Promise<JsonRecord> {
  if (demoMode) return DEMO_CONFIG;
  return asRecord(await readJson("/api/config", signal));
}

function parseSseBlock(block: string): StreamEvent | null {
  let eventId: string | undefined;
  const dataLines = block.split("\n").flatMap((line) => {
    const normalized = line.endsWith("\r") ? line.slice(0, -1) : line;
    if (normalized.startsWith("id:")) eventId = normalized.slice(3).trimStart();
    return normalized.startsWith("data:") ? [normalized.slice(5).trimStart()] : [];
  });
  if (!dataLines.length) return null;
  const text = dataLines.join("\n");
  try {
    const parsed = asRecord(JSON.parse(text));
    return {
      node: asText(parsed.node, "message"),
      data: asRecord(parsed.data),
      id: typeof parsed.id === "string" ? parsed.id : eventId,
      receivedAt: Date.now(),
    };
  } catch {
    return { node: "error", data: { message: "The backend sent an unreadable SSE event." }, receivedAt: Date.now() };
  }
}

export async function streamQuery(
  prompt: string,
  onEvent: (event: StreamEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const response = await fetch("/api/query/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({ user_query: prompt }),
    signal,
  });
  if (!response.ok) throw new Error(`Query request failed (${response.status}).`);
  if (!response.body) throw new Error("The backend returned no streaming response body.");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finished = false;
  let terminalEvent = false;
  try {
    while (!finished && !terminalEvent) {
      const result = await reader.read();
      finished = result.done;
      if (result.value) buffer += decoder.decode(result.value, { stream: !finished });
      else if (finished) buffer += decoder.decode();
      const blocks = buffer.split(/\r?\n\r?\n/);
      buffer = blocks.pop() ?? "";
      for (const block of blocks) {
        const event = parseSseBlock(block);
        if (!event) continue;
        onEvent(event);
        if (event.node === "done" || event.node === "error") {
          terminalEvent = true;
          break;
        }
      }
    }
    if (!terminalEvent && buffer.trim()) {
      const event = parseSseBlock(buffer);
      if (event) {
        onEvent(event);
        terminalEvent = event.node === "done" || event.node === "error";
      }
    }
    if (!terminalEvent) throw new Error("The SSE stream ended before a terminal event. The run may still be active; Chiro cannot safely replay this POST without a backend resume protocol. Check run history before starting a new request.");
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}

export async function executeQuery(
  prompt: string,
  onEvent: (event: StreamEvent) => void,
  signal: AbortSignal,
  demoMode: boolean,
): Promise<void> {
  if (demoMode) return runDemoQuery(prompt, onEvent, signal);
  return streamQuery(prompt, onEvent, signal);
}

export function eventText(event: StreamEvent): string | undefined {
  const data = event.data;
  const direct = data.final_response ?? data.response ?? data.output ?? data.content ?? data.message;
  if (typeof direct === "string") return direct;
  if (direct && typeof direct === "object") {
    const record = asRecord(direct);
    const text = record.text ?? record.content ?? record.final_response;
    if (typeof text === "string") return text;
  }
  const nested = asArray(data.outputs).map(asRecord).find((item) => typeof item.output === "string");
  return nested && typeof nested.output === "string" ? nested.output : undefined;
}
