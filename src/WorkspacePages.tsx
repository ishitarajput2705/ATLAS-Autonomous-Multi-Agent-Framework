import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity, ArrowDownRight, ArrowRight, Bot, CheckCircle2, ChevronDown,
  ChevronRight, Circle, CircleAlert, Clock3, Code2, Cpu, ExternalLink,
  FilePlus2, FolderKanban, FolderPlus, History, Image, LoaderCircle, Plus,
  PlugZap, Radio, RefreshCw, Search, Server, Settings2, Sparkles, Workflow,
  XCircle, Zap,
} from "lucide-react";
import { loadConfig, loadHistory, loadModels } from "./api";
import type { HistoryRecord, JsonRecord, ModelRecord } from "./types";
import { asArray, asNumber, asRecord, asText } from "./types";

type SharedProps = { demoMode: boolean };

function Heading({ eyebrow, title, description, action }: { eyebrow: string; title: string; description: string; action?: React.ReactNode }) {
  return <div className="page-heading workspace-page-heading"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{action && <div className="heading-actions">{action}</div>}</div>;
}

function PreviewNote({ children = "Preview interface · backend connection not configured" }: { children?: React.ReactNode }) {
  return <div className="workspace-preview-note"><Sparkles size={14} /><span>{children}</span></div>;
}

function ErrorNotice({ message, retry }: { message: string; retry?: () => void }) {
  return <div className="error-banner"><CircleAlert size={16} /><span>{message}</span>{retry && <button onClick={retry}>Retry</button>}</div>;
}

function EmptyNotice({ icon, title, description }: { icon: React.ReactNode; title: string; description: string }) {
  return <div className="module-empty"><span className="module-empty-icon">{icon}</span><strong>{title}</strong><p>{description}</p></div>;
}

function StatusBadge({ state, children }: { state: "connected" | "preview" | "offline" | "unconfigured"; children: React.ReactNode }) {
  return <span className={`module-status ${state}`}><i />{children}</span>;
}

export function ComputerPage({ demoMode }: SharedProps) {
  const [models, setModels] = useState<ModelRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController(); setLoading(true); setError("");
    void loadModels(demoMode, controller.signal).then(setModels).catch((cause) => setError(cause instanceof Error ? cause.message : "Could not load model registry.")).finally(() => setLoading(false));
    return () => controller.abort();
  }, [demoMode, reload]);
  const localModels = models.filter((model) => !model.isApi && model.backend.toLowerCase() === "ollama");
  const loaded = localModels.filter((model) => model.loaded);
  return <div className="page-stack workspace-module-page">
    {demoMode && <PreviewNote>Preview data · sample local models only; no computer or Ollama service is connected.</PreviewNote>}
    <Heading eyebrow="COMPUTE ENVIRONMENT" title="Computer" description="See the local model runtime and the models available to Chiro." action={<button className="secondary-button" onClick={() => setReload((value) => value + 1)}><RefreshCw size={14} /> Refresh</button>} />
    <section className="computer-hero">
      <div className="computer-symbol"><Cpu size={24} /></div>
      <div className="computer-intro"><span className="eyebrow">LOCAL RUNTIME</span><h2>Ollama computer</h2><p>Local model availability reported by Chiro’s model registry.</p></div>
      <StatusBadge state={demoMode ? "preview" : localModels.length ? "connected" : "unconfigured"}>{demoMode ? "Preview status" : localModels.length ? "Registry available" : "No local models"}</StatusBadge>
    </section>
    <div className="computer-metrics"><div><span>Registered local models</span><strong>{loading ? "—" : localModels.length}</strong></div><div><span>Currently loaded</span><strong>{loading ? "—" : loaded.length}</strong></div><div><span>Runtime controls</span><strong>Not configured</strong></div></div>
    {error && <ErrorNotice message={error} retry={() => setReload((value) => value + 1)} />}
    <section className="workspace-module-card"><div className="workspace-module-head"><div><h2>Local model inventory</h2><p>{demoMode ? "Illustrative preview list" : "Returned by GET /models"}</p></div><span className="mini-counter">{localModels.length} MODELS</span></div>
      {loading ? <div className="module-loading"><LoaderCircle className="spin" size={16} /> Reading registry…</div> : localModels.length ? <div className="computer-model-list">{localModels.map((model) => <div className="computer-model-row" key={model.id}><span className="small-model-icon"><Cpu size={15} /></span><span className="computer-model-name"><strong>{model.id}</strong><small>{model.backend} · {model.role}</small></span><StatusBadge state={demoMode ? "preview" : model.loaded ? "connected" : "offline"}>{demoMode ? "Sample" : model.loaded ? "Loaded" : "Idle"}</StatusBadge><span className="computer-vram">{model.vramGb === undefined ? "—" : `${model.vramGb} GB`}</span></div>)}</div> : <EmptyNotice icon={<Cpu size={20} />} title="No local models registered" description="When your Chiro backend returns Ollama models, their availability will show here." />}
    </section>
    <div className="service-boundary-note"><CircleAlert size={15} /><span><strong>Control panel not connected.</strong> The supplied backend contract only reports model availability. Start/stop, local filesystem, and computer-control actions need a backend endpoint before they can be enabled.</span></div>
  </div>;
}

export function PluginsPage({ demoMode }: SharedProps) {
  const [config, setConfig] = useState<JsonRecord>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController(); setLoading(true); setError("");
    void loadConfig(demoMode, controller.signal).then(setConfig).catch((cause) => setError(cause instanceof Error ? cause.message : "Could not load tool registry.")).finally(() => setLoading(false));
    return () => controller.abort();
  }, [demoMode, reload]);
  const tools = asArray(config.tools ?? config.registered_tools);
  const servers = asArray(config.mcp_servers ?? config.plugins ?? config.connectors);
  return <div className="page-stack workspace-module-page">
    {demoMode && <PreviewNote>Preview data · example tool list; MCP connections are not live.</PreviewNote>}
    <Heading eyebrow="INTEGRATION HUB" title="Plugins" description="Inspect agent tools and MCP server connections available to Chiro." action={<button className="secondary-button" onClick={() => setReload((value) => value + 1)}><RefreshCw size={14} /> Refresh</button>} />
    <div className="integration-banner"><span className="integration-banner-icon"><PlugZap size={20} /></span><div><span className="eyebrow">MODEL CONTEXT PROTOCOL</span><h2>MCP connections</h2><p>Connect external tools and data sources to Chiro through MCP when the backend bridge is ready.</p></div><StatusBadge state="unconfigured">No MCP bridge</StatusBadge></div>
    {error && <ErrorNotice message={error} retry={() => setReload((value) => value + 1)} />}
    <div className="workspace-module-card"><div className="workspace-module-head"><div><h2>Connected servers</h2><p>Connection state is only shown when the backend reports it.</p></div><span className="mini-counter">{servers.length} SERVERS</span></div>
      {loading ? <div className="module-loading"><LoaderCircle className="spin" size={16} /> Reading MCP status…</div> : servers.length ? <div className="integration-list">{servers.map((server, index) => {
        const row = asRecord(server); const name = asText(row.name ?? row.id, `MCP server ${index + 1}`); const connected = row.connected === true || row.status === "connected";
        return <div className="integration-row" key={name}><span className="integration-logo"><PlugZap size={16} /></span><div className="integration-copy"><strong>{name}</strong><small>{asText(row.url ?? row.transport, "Connection details not supplied")}</small></div><StatusBadge state={demoMode ? "preview" : connected ? "connected" : "offline"}>{demoMode ? "Sample" : connected ? "Connected" : asText(row.status, "Disconnected")}</StatusBadge></div>;
      })}</div> : <EmptyNotice icon={<PlugZap size={20} />} title="No MCP servers reported" description="The current FastAPI guide has no MCP connection-management endpoint. This panel is ready for the server list and connect/disconnect APIs." />}
    </div>
    <div className="workspace-module-card"><div className="workspace-module-head"><div><h2>Agent tool registry</h2><p>{demoMode ? "Illustrative examples only" : "Tools returned by GET /config"}</p></div><span className="mini-counter">{tools.length} TOOLS</span></div>
      {loading ? <div className="module-loading"><LoaderCircle className="spin" size={16} /> Reading tools…</div> : tools.length ? <div className="tool-chip-list">{tools.map((tool, index) => { const row = asRecord(tool); const label = typeof tool === "string" ? tool : asText(row.name ?? row.id, `Tool ${index + 1}`); return <span className={`tool-chip ${demoMode ? "is-preview" : ""}`} key={`${label}-${index}`}><Code2 size={14} />{label}{demoMode ? <Sparkles size={13} /> : <CheckCircle2 size={13} />}</span>; })}</div> : <EmptyNotice icon={<Code2 size={20} />} title="No tools registered" description="Tools available to agent execution will appear here." />}
    </div>
  </div>;
}

const previewWorkflows = [
  { name: "Daily research digest", trigger: "Weekdays · 08:30", state: "Draft" },
  { name: "Model health watch", trigger: "Every 30 minutes", state: "Draft" },
  { name: "New task triage", trigger: "On task created", state: "Draft" },
];

export function AutomationsPage() {
  return <div className="page-stack workspace-module-page">
    <PreviewNote>Integration not configured · workflow actions are not connected to n8n.</PreviewNote>
    <Heading eyebrow="WORKFLOW AUTOMATION" title="Automations" description="A home for recurring and event-driven Chiro workflows, powered by n8n when connected." action={<button className="primary-button" disabled title="Connect n8n after the backend integration is available"><Plus size={14} /> New automation</button>} />
    <section className="automation-hero"><div className="automation-mark"><Workflow size={25} /></div><div><span className="eyebrow">N8N WORKFLOW BRIDGE</span><h2>Automate the repeatable work</h2><p>Schedule a Chiro run, react to a task event, or hand a finished result to another system.</p></div><StatusBadge state="unconfigured">Not connected</StatusBadge></section>
    <div className="automation-stats"><div><Activity size={16} /><span>Active workflows</span><strong>—</strong></div><div><Clock3 size={16} /><span>Runs this week</span><strong>—</strong></div><div><Circle size={16} /><span>Next scheduled</span><strong>Not configured</strong></div></div>
    <div className="workspace-module-card"><div className="workspace-module-head"><div><h2>Workflow templates</h2><p>Examples to shape the future n8n integration · not connected or runnable yet.</p></div><span className="mini-counter">3 EXAMPLES</span></div><div className="automation-list">{previewWorkflows.map((item) => <div className="automation-row" key={item.name}><span className="automation-row-icon"><Workflow size={16} /></span><div className="automation-copy"><strong>{item.name}</strong><small>{item.trigger}</small></div><StatusBadge state="preview">Template</StatusBadge><button className="icon-button" disabled aria-label="Open workflow template"><ChevronRight size={16} /></button></div>)}</div></div>
    <div className="service-boundary-note"><CircleAlert size={15} /><span>Connect n8n by adding a Chiro backend integration endpoint and credentials on the server. This UI does not call n8n or create workflows yet.</span></div>
  </div>;
}

type ProjectPreview = { id: string; name: string; createdAt: string; tasks: number };
const PROJECTS_KEY = "chiro.preview.projects.v1";

function readProjects(): ProjectPreview[] {
  try {
    const parsed: unknown = JSON.parse(window.localStorage.getItem(PROJECTS_KEY) ?? "[]");
    return Array.isArray(parsed) ? parsed.filter((item): item is ProjectPreview => Boolean(item && typeof item === "object" && typeof item.name === "string")) : [];
  } catch { return []; }
}

export function ProjectsPage() {
  const [projects, setProjects] = useState<ProjectPreview[]>([]);
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  useEffect(() => setProjects(readProjects()), []);
  const createProject = (event: FormEvent) => {
    event.preventDefault();
    const clean = name.trim();
    if (!clean) return;
    const project: ProjectPreview = { id: `preview-${Date.now()}`, name: clean, createdAt: new Date().toISOString(), tasks: 0 };
    const next = [project, ...projects];
    try { window.localStorage.setItem(PROJECTS_KEY, JSON.stringify(next)); setProjects(next); window.dispatchEvent(new Event("chiro:projects-updated")); setName(""); setError(""); }
    catch { setError("This browser could not save preview projects. Check local storage availability."); }
  };
  return <div className="page-stack workspace-module-page">
    <PreviewNote>Local preview projects · stored only in this browser, not on the Chiro backend.</PreviewNote>
    <Heading eyebrow="WORK ORGANIZATION" title="Projects" description="Group Chiro tasks by customer, initiative, or area of work." />
    <form className="project-create-form" onSubmit={createProject}><span className="project-create-icon"><FolderPlus size={18} /></span><input value={name} onChange={(event) => setName(event.target.value)} placeholder="Name a project…" aria-label="Project name" maxLength={80} /><button className="primary-button" type="submit" disabled={!name.trim()}><Plus size={14} /> Create project</button></form>
    {error && <ErrorNotice message={error} />}
    <div className="workspace-module-card"><div className="workspace-module-head"><div><h2>Your projects</h2><p>{projects.length ? `${projects.length} browser-only preview ${projects.length === 1 ? "project" : "projects"}` : "New projects created here stay in this browser until a backend is added."}</p></div><span className="mini-counter">{projects.length} PROJECTS</span></div>
      {projects.length ? <div className="project-list">{projects.map((project) => <article className="project-card" key={project.id}><span className="project-mark"><FolderKanban size={18} /></span><div className="project-copy"><strong>{project.name}</strong><small>Created {new Date(project.createdAt).toLocaleDateString()} · {project.tasks} tasks</small></div><StatusBadge state="preview">Browser only</StatusBadge><ChevronRight size={16} /></article>)}</div> : <EmptyNotice icon={<FolderKanban size={20} />} title="Start your first project" description="Create a browser-only project to preview the organization flow. Project sync and shared membership need a backend service." />}
    </div>
  </div>;
}

export function TasksPage({ demoMode }: SharedProps) {
  const [history, setHistory] = useState<HistoryRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [reload, setReload] = useState(0);
  const [expanded, setExpanded] = useState<string | null>(null);
  useEffect(() => {
    const controller = new AbortController(); setLoading(true); setError("");
    void loadHistory(100, demoMode, controller.signal).then(setHistory).catch((cause) => setError(cause instanceof Error ? cause.message : "Could not load task history.")).finally(() => setLoading(false));
    return () => controller.abort();
  }, [demoMode, reload]);
  const filtered = useMemo(() => history.filter((item) => `${item.description} ${item.modelUsed}`.toLowerCase().includes(search.toLowerCase())), [history, search]);
  return <div className="page-stack workspace-module-page">
    {demoMode && <PreviewNote>Preview task history · sample records; not real Chiro runs.</PreviewNote>}
    <Heading eyebrow="TASK HISTORY" title="Tasks" description="Review recent Chiro requests and inspect the outcome records returned by the backend." action={<button className="secondary-button" onClick={() => setReload((value) => value + 1)}><RefreshCw size={14} /> Refresh</button>} />
    <div className="task-toolbar"><div><strong>{loading ? "Loading…" : `${filtered.length} runs`}</strong><span>{demoMode ? "Example history" : "From GET /history"}</span></div><label className="search-input"><Search size={15} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search task history" /></label></div>
    {error && <ErrorNotice message={error} retry={() => setReload((value) => value + 1)} />}
    {loading ? <div className="module-loading"><LoaderCircle className="spin" size={17} /> Loading tasks…</div> : filtered.length ? <div className="task-history-list">{filtered.map((task) => <article className="task-history-card" key={task.id}><button className="task-history-row" onClick={() => setExpanded(expanded === task.id ? null : task.id)}><span className={`task-history-result ${task.passed === true ? "good" : task.passed === false ? "bad" : "unknown"}`}>{task.passed === true ? <CheckCircle2 size={16} /> : task.passed === false ? <XCircle size={16} /> : <Circle size={15} />}</span><span className="task-history-copy"><strong>{task.description}</strong><small>{task.modelUsed}{task.createdAt ? ` · ${task.createdAt}` : ""}</small></span><span className="task-history-confidence">{task.confidence === undefined ? "—" : `${Math.round(task.confidence * 100)}%`}</span>{expanded === task.id ? <ChevronDown size={15} /> : <ChevronRight size={15} />}</button>{expanded === task.id && <pre className="task-history-raw">{JSON.stringify(task.raw, null, 2)}</pre>}</article>)}</div> : <EmptyNotice icon={<History size={20} />} title="No tasks found" description="Run a Chiro task or adjust your search to see history here." />}
  </div>;
}

const libraryTemplates = [
  { title: "Research brief", category: "Research", icon: <Search size={17} />, prompt: "Create a concise research brief with key findings, source links, and a recommendation." },
  { title: "Code review", category: "Engineering", icon: <Code2 size={17} />, prompt: "Review this code for bugs, security risks, and maintainability. Explain findings by severity." },
  { title: "Compare options", category: "Analysis", icon: <ArrowDownRight size={17} />, prompt: "Compare the options I provide using explicit criteria, trade-offs, and a clear recommendation." },
  { title: "Task breakdown", category: "Planning", icon: <Workflow size={17} />, prompt: "Break this goal into dependent subtasks and recommend how a multi-agent team should execute them." },
];

export function LibraryPage() {
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const visibleTemplates = libraryTemplates.filter((template) => `${template.title} ${template.category}`.toLowerCase().includes(search.toLowerCase()));
  const launch = (prompt: string) => { window.sessionStorage.setItem("chiro.starter-prompt", prompt); navigate("/"); };
  return <div className="page-stack workspace-module-page">
    <PreviewNote>Starter templates · static examples ready to adapt.</PreviewNote>
    <Heading eyebrow="PROMPT LIBRARY" title="Library" description="Reusable starting points for common Chiro tasks." />
    <div className="library-toolbar"><label className="search-input"><Search size={15} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search templates" aria-label="Search templates" /></label><span className="mini-counter">{visibleTemplates.length} STARTERS</span></div>
    {visibleTemplates.length ? <div className="library-template-grid">{visibleTemplates.map((template) => <article className="library-template" key={template.title}><div className="library-template-top"><span className="library-template-icon">{template.icon}</span><span className="template-category">{template.category}</span></div><h2>{template.title}</h2><p>{template.prompt}</p><button className="secondary-button" onClick={() => launch(template.prompt)}>Use starter <ArrowRight size={13} /></button></article>)}</div> : <div className="workspace-module-card"><EmptyNotice icon={<Search size={20} />} title="No matching starters" description="Try a different search term." /></div>}
  </div>;
}

export function CreationsPage() {
  return <div className="page-stack workspace-module-page">
    <PreviewNote>Waiting for backend artifact/file outputs.</PreviewNote>
    <Heading eyebrow="OUTPUTS & FILES" title="Creations" description="A home for reports, generated files, code, and other outputs produced by Chiro tasks." />
    <section className="creations-welcome"><span className="creations-icon"><Image size={23} /></span><h2>Artifacts from your work, together</h2><p>When the backend returns task artifacts and file links, they’ll be collected here with their source task and creation date.</p><div className="creations-types"><span><FilePlus2 size={14} /> Documents</span><span><Image size={14} /> Images</span><span><Code2 size={14} /> Code</span></div><StatusBadge state="unconfigured">Artifact API not connected</StatusBadge></section>
  </div>;
}
