import express, { type NextFunction, type Request, type Response } from "express";
import { createServer as createViteServer } from "vite";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const app = express();
const port = Number(process.env.PORT ?? 3000);
const apiBase = (process.env.CHIRO_API_BASE ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
const demoMode = process.env.CHIRO_DEMO_MODE !== "false";
const isProduction = process.env.NODE_ENV === "production";

app.disable("x-powered-by");
app.use(express.json({ limit: "256kb" }));

app.get("/api/health", async (_req, res) => {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 2500);
  try {
    const upstream = await fetch(`${apiBase}/models`, { signal: controller.signal, headers: { Accept: "application/json" } });
    res.json({
      connected: upstream.ok,
      demoMode,
      message: upstream.ok ? "FastAPI backend is reachable." : `FastAPI returned status ${upstream.status}.`,
      checkedAt: new Date().toISOString(),
    });
  } catch {
    res.json({
      connected: false,
      demoMode,
      message: demoMode ? "FastAPI is not connected; sample preview data is active." : "FastAPI is not connected.",
      checkedAt: new Date().toISOString(),
    });
  } finally {
    clearTimeout(timeout);
  }
});

function configuredStatus(value: unknown): boolean {
  if (typeof value === "boolean") return value;
  if (value === null || value === undefined) return false;
  if (typeof value === "object") {
    const record = value as Record<string, unknown>;
    if (typeof record.configured === "boolean") return record.configured;
    if (typeof record.set === "boolean") return record.set;
    return Object.keys(record).length > 0;
  }
  if (typeof value === "string") {
    const normalized = value.trim().toLowerCase();
    return normalized !== "" && !["not set", "unset", "missing", "none", "null", "false", "not configured"].includes(normalized);
  }
  return Boolean(value);
}

function redactSensitive(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(redactSensitive);
  if (value && typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    const secretName = /(api[_-]?key|access[_-]?key|client[_-]?secret|token|secret|password|credential|private[_-]?key|authorization|bearer|auth)/i;
    const containsSecretName = entries.some(([field, child]) =>
      ["name", "env", "environment", "variable", "key"].includes(field.toLowerCase()) && typeof child === "string" && secretName.test(child),
    );
    const result: Record<string, unknown> = {};
    for (const [key, child] of entries) {
      if (/(api[_-]?key|access[_-]?key|client[_-]?secret|token|secret|password|credential|private[_-]?key|authorization|bearer|auth|key)$/i.test(key) || (key.toLowerCase() === "value" && containsSecretName)) {
        result[key] = { configured: configuredStatus(child) };
      } else {
        result[key] = redactSensitive(child);
      }
    }
    return result;
  }
  return value;
}

async function proxyRequest(req: Request, res: Response, next: NextFunction, endpoint: string, method: "GET" | "POST") {
  const controller = new AbortController();
  const timeout = method === "POST" ? setTimeout(() => controller.abort(), 300_000) : setTimeout(() => controller.abort(), 20_000);
  if (method === "POST") {
    res.on("close", () => {
      if (!res.writableEnded) controller.abort();
    });
  }

  try {
    const url = new URL(`${apiBase}${endpoint}`);
    if (method === "GET") {
      for (const [key, value] of Object.entries(req.query)) {
        if (typeof value === "string") url.searchParams.set(key, value);
      }
    }
    const upstream = await fetch(url, {
      method,
      headers: method === "POST" ? { "Content-Type": "application/json", Accept: "text/event-stream" } : { Accept: "application/json" },
      body: method === "POST" ? JSON.stringify(req.body ?? {}) : undefined,
      signal: controller.signal,
    });

    res.status(upstream.status);
    const contentType = upstream.headers.get("content-type");
    if (contentType) res.setHeader("Content-Type", contentType);
    if (method === "POST") {
      res.setHeader("Cache-Control", "no-cache, no-transform");
      res.setHeader("X-Accel-Buffering", "no");
    }
    if (!upstream.body) {
      res.end();
      return;
    }

    if (method === "POST") {
      const reader = upstream.body.getReader();
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done || res.destroyed) break;
          res.write(Buffer.from(value));
        }
      } finally {
        reader.releaseLock();
      }
      if (!res.destroyed) res.end();
      return;
    }

    const text = await upstream.text();
    if (endpoint === "/config" && upstream.ok) {
      try {
        res.json(redactSensitive(JSON.parse(text)));
      } catch {
        res.type("text/plain").send("The backend returned invalid configuration JSON.");
      }
      return;
    }
    res.send(text);
  } catch (error) {
    if (res.headersSent || res.destroyed) return;
    const message = error instanceof Error && error.name === "AbortError" ? "The request to FastAPI timed out." : "Could not reach the FastAPI backend.";
    res.status(502).json({ error: message });
    if (process.env.NODE_ENV !== "production") console.warn(`[chiro-proxy] ${endpoint}:`, error instanceof Error ? error.message : error);
  } finally {
    clearTimeout(timeout);
    if (res.headersSent && res.writableEnded) return;
  }
  void next;
}

app.get("/api/models", (req, res, next) => void proxyRequest(req, res, next, "/models", "GET"));
app.get("/api/history", (req, res, next) => void proxyRequest(req, res, next, "/history", "GET"));
app.get("/api/memory/stats", (req, res, next) => void proxyRequest(req, res, next, "/memory/stats", "GET"));
app.get("/api/config", (req, res, next) => void proxyRequest(req, res, next, "/config", "GET"));
app.post("/api/query/stream", (req, res, next) => void proxyRequest(req, res, next, "/query/stream", "POST"));
app.all("/api/*", (_req, res) => res.status(404).json({ error: "Unknown Chiro API route." }));

if (isProduction) {
  const dist = path.join(root, "dist");
  app.use(express.static(dist));
  app.get("*", (_req, res) => res.sendFile(path.join(dist, "index.html")));
} else {
  const vite = await createViteServer({
    configFile: path.join(root, "vite.config.ts"),
    server: { middlewareMode: true, hmr: { server: undefined } },
    appType: "spa",
  });
  app.use(vite.middlewares);
}

app.listen(port, "0.0.0.0", () => {
  console.log(`Chiro workspace listening on http://0.0.0.0:${port}`);
  console.log(`FastAPI upstream configured: ${Boolean(process.env.CHIRO_API_BASE)}`);
});
