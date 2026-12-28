import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { Link, NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import {
  Activity, AlertCircle, ArrowDown, ArrowLeft, ArrowRight, ArrowUp, BadgeCheck,
  Bot, Boxes, BrainCircuit, Bookmark, Check, CheckCircle2, ChevronDown, ChevronRight,
  Circle, CircleHelp, CircleX, Clock3, Code2, Command, Cpu, Database,
  ExternalLink, FileText, FolderKanban, Gauge, GitBranch, Globe2, History,
  Layers3, LibraryBig, LoaderCircle, Menu, MessageSquare, Monitor,
  MoreHorizontal, PanelLeftClose, PanelLeftOpen, Play, Plus, Radio, RefreshCw,
  Search, Send, Settings2, ShieldCheck, Sparkles, Square, StopCircle,
  Workflow, X, Zap, PlugZap, Image as ImageIcon,
} from "lucide-react";
import { executeQuery, eventText, getHealth, loadConfig, loadHistory, loadMemoryStats, loadModels } from "./api";
import type { HealthStatus, HistoryRecord, JsonRecord, ModelRecord, StreamEvent } from "./types";
import { asArray, asNumber, asRecord, asText, displayValue } from "./types";
import { AutomationsPage, ComputerPage, CreationsPage, LibraryPage, PluginsPage, ProjectsPage, TasksPage } from "./WorkspacePages";

const HealthContext = createContext<{ health: HealthStatus; demoMode: boolean; refresh: () => void }>(
  { health: { connected: false, demoMode: false }, demoMode: false, refresh: () => undefined },
);
const stageNames = ["planner", "router", "executor", "critic", "verifier", "assembler"] as const;
type StageName = typeof stageNames[number];
type ChatMessage = { id: string; role: "user" | "assistant"; content: string; demo?: boolean; failed?: boolean };

function useBackend() {
  return useContext(HealthContext);
}

function App() {
  const [health, setHealth] = useState<HealthStatus>({ connected: false, demoMode: false });
  const [refreshToken, setRefreshToken] = useState(0);
  const refresh = useCallback(() => setRefreshToken((value) => value + 1), []);
  useEffect(() => {
    const controller = new AbortController();
    void getHealth(controller.signal).then(setHealth);
    const interval = window.setInterval(() => void getHealth().then(setHealth), 20000);
    return () => { controller.abort(); window.clearInterval(interval); };
  }, [refreshToken]);
  const demoMode = !health.connected && health.demoMode;
  const context = useMemo(() => ({ health, demoMode, refresh }), [health, demoMode, refresh]);

  return (
    <HealthContext.Provider value={context}>
      <WorkspaceShell>
        <Routes>
          <Route path="/" element={<ChatPage />} />
          <Route path="/pipeline" element={<PipelinePage />} />
          <Route path="/models" element={<ModelsPage />} />
          <Route path="/memory" element={<MemoryPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/computer" element={<ComputerPage demoMode={demoMode} />} />
          <Route path="/plugins" element={<PluginsPage demoMode={demoMode} />} />
          <Route path="/automations" element={<AutomationsPage />} />
          <Route path="/projects" element={<ProjectsPage />} />
          <Route path="/tasks" element={<TasksPage demoMode={demoMode} />} />
          <Route path="/library" element={<LibraryPage />} />
          <Route path="/creations" element={<CreationsPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </WorkspaceShell>
    </HealthContext.Provider>
  );
}

function WorkspaceShell({ children }: { children: ReactNode }) {
  const { health, demoMode, refresh } = useBackend();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const titles: Record<string, string> = { "/": "New task", "/pipeline": "Pipeline", "/models": "Models", "/memory": "Memory", "/settings": "Settings", "/computer": "Computer", "/plugins": "Plugins", "/automations": "Automations", "/projects": "Projects", "/tasks": "Tasks", "/library": "Library", "/creations": "Creations" };
  const pageTitle = titles[location.pathname] ?? "Workspace";
  useEffect(() => {
    const keydown = (event: WindowEventMap["keydown"]) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        navigate("/");
        window.dispatchEvent(new Event("chiro:new-task"));
      }
    };
    window.addEventListener("keydown", keydown);
    return () => window.removeEventListener("keydown", keydown);
  }, [navigate]);

  return (
    <div className={`workspace ${collapsed ? "is-collapsed" : ""}`}>
      {mobileOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
      <aside className={`sidebar ${mobileOpen ? "mobile-open" : ""}`}>
        <div className="brand-row">
          <Link className="brand-link" to="/" onClick={() => setMobileOpen(false)}>
            <img src="/chiro-mark.svg" className="brand-mark" alt="" />
            <span className="brand-word">chiro<span className="brand-period">.</span><small>AGENT WORKSPACE</small></span>
          </Link>
          <button className="sidebar-collapse" title={collapsed ? "Expand navigation" : "Collapse navigation"} onClick={() => setCollapsed((value) => !value)}>
            {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
          </button>
          <button className="mobile-close" aria-label="Close navigation" onClick={() => setMobileOpen(false)}><X size={18} /></button>
        </div>
        <Link className="new-task-button" to="/" onClick={() => { setMobileOpen(false); window.dispatchEvent(new Event("chiro:new-task")); }}>
          <Plus size={16} strokeWidth={2.4} /><span>New task</span><kbd>⌘ K</kbd>
        </Link>
        <nav className="side-nav" aria-label="Main navigation">
          <div className="nav-label">WORKSPACE</div>
          <NavItem to="/" label="Chat" icon={<MessageSquare size={17} />} onNavigate={() => setMobileOpen(false)} />
          <NavItem to="/computer" label="Computer" icon={<Monitor size={17} />} onNavigate={() => setMobileOpen(false)} />
          <NavItem to="/models" label="Agents & models" icon={<Bot size={17} />} onNavigate={() => setMobileOpen(false)} />
          <NavItem to="/plugins" label="Plugins" icon={<PlugZap size={17} />} onNavigate={() => setMobileOpen(false)} />
          <NavItem to="/library" label="Library" icon={<LibraryBig size={17} />} onNavigate={() => setMobileOpen(false)} />
          <NavItem to="/creations" label="Creations" icon={<ImageIcon size={17} />} onNavigate={() => setMobileOpen(false)} />
          <div className="nav-label nav-label-spaced">AUTOMATIONS</div>
          <NavItem to="/automations" label="n8n workflows" icon={<Workflow size={17} />} onNavigate={() => setMobileOpen(false)} />
          <div className="nav-section-heading"><span className="nav-label nav-label-spaced">PROJECTS</span><Link to="/projects" className="nav-add" aria-label="Create project" title="Create project" onClick={() => setMobileOpen(false)}><Plus size={13} /></Link></div>
          <NavItem to="/projects" label="All projects" icon={<FolderKanban size={17} />} onNavigate={() => setMobileOpen(false)} />
          <ProjectQuickLinks collapsed={collapsed} />
          <div className="nav-label nav-label-spaced">TASKS & SYSTEM</div>
          <NavItem to="/tasks" label="Task history" icon={<History size={17} />} onNavigate={() => setMobileOpen(false)} />
          <NavItem to="/pipeline" label="Pipeline" icon={<GitBranch size={17} />} onNavigate={() => setMobileOpen(false)} />
          <NavItem to="/memory" label="Memory" icon={<BrainCircuit size={17} />} onNavigate={() => setMobileOpen(false)} />
          <NavItem to="/settings" label="Settings" icon={<Settings2 size={17} />} onNavigate={() => setMobileOpen(false)} />
        </nav>
        <div className="sidebar-bottom">
          <div className={`connection-card ${health.connected ? "is-connected" : demoMode ? "is-demo" : "is-disconnected"}`}>
            <span className="connection-dot" />
            <span className="connection-copy"><strong>{health.connected ? "Backend connected" : demoMode ? "Preview workspace" : "Backend offline"}</strong><small>{health.connected ? "FastAPI is reachable" : demoMode ? "Sample data is active" : "Waiting for FastAPI"}</small></span>
            <button onClick={refresh} className="refresh-icon" title="Refresh backend status"><RefreshCw size={14} /></button>
          </div>
          <button className="profile-row" onClick={() => { window.location.href = "/settings"; }}>
            <span className="profile-avatar">C</span><span className="profile-copy"><strong>Chiro system</strong><small>Local workspace</small></span><MoreHorizontal size={17} />
          </button>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <button className="mobile-menu" aria-label="Open navigation" onClick={() => setMobileOpen(true)}><Menu size={20} /></button>
          <div className="breadcrumbs"><span className="crumb-muted">Chiro</span><ChevronRight size={14} /><span>{pageTitle}</span></div>
          <div className="topbar-actions">
            {demoMode ? <span className="preview-pill"><span /> Preview data</span> : null}
            <button className={`backend-pill ${health.connected ? "online" : "offline"}`} onClick={refresh} title={health.message ?? "Check backend"}>
              {health.connected ? <Radio size={14} /> : <Circle size={13} />}
              <span>{health.connected ? "API online" : "API offline"}</span>
            </button>
            <button className="help-button" title="Chiro workspace"><CircleHelp size={17} /></button>
          </div>
        </header>
        <main className="page-content" key={location.pathname}>{children}</main>
      </div>
    </div>
  );
}

function NavItem({ to, label, icon, onNavigate }: { to: string; label: string; icon: ReactNode; onNavigate: () => void }) {
  return <NavLink to={to} end={to === "/"} onClick={onNavigate} className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
    {icon}<span>{label}</span>{to === "/pipeline" && <span className="nav-live-dot" />}
  </NavLink>;
}

function ProjectQuickLinks({ collapsed }: { collapsed: boolean }) {
  const [projects, setProjects] = useState<Array<{ id: string; name: string }>>([]);
  useEffect(() => {
    const load = () => {
      try {
        const saved = JSON.parse(window.localStorage.getItem("chiro.preview.projects.v1") ?? "[]") as unknown;
        if (Array.isArray(saved)) setProjects(saved.slice(0, 3).filter((project): project is { id: string; name: string } => Boolean(project && typeof project === "object" && "id" in project && "name" in project && typeof project.name === "string")));
      } catch { setProjects([]); }
    };
    load(); window.addEventListener("chiro:projects-updated", load);
    return () => window.removeEventListener("chiro:projects-updated", load);
  }, []);
  if (!projects.length) return null;
  return <div className="project-quick-links" aria-label={collapsed ? "Recent projects" : undefined}>{projects.map((project) => <Link key={project.id} to="/projects" className="project-quick-link" title={project.name}><span className="project-quick-dot" /><span>{project.name}</span></Link>)}</div>;
}

function PageHeading({ eyebrow, title, subtitle, right }: { eyebrow?: string; title: string; subtitle: string; right?: ReactNode }) {
  return <div className="page-heading"><div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1><p>{subtitle}</p></div>{right && <div className="heading-actions">{right}</div>}</div>;
}

function DemoBanner() {
  const { demoMode } = useBackend();
  if (!demoMode) return null;
  return <div className="demo-banner"><Sparkles size={15} /><span><strong>Preview data</strong> — sample records and simulated runs are shown because FastAPI is not connected. No model is being called.</span><Link to="/settings">Configure connection <ArrowRight size={13} /></Link></div>;
}

function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return <div className="error-banner"><AlertCircle size={17} /><span>{message}</span>{onRetry && <button onClick={onRetry}>Try again</button>}</div>;
}

function EmptyState({ icon, title, body, action }: { icon: ReactNode; title: string; body: string; action?: ReactNode }) {
  return <div className="empty-state"><div className="empty-icon">{icon}</div><h3>{title}</h3><p>{body}</p>{action}</div>;
}

function ChatPage() {
  const { demoMode } = useBackend();
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [workTab, setWorkTab] = useState<"browser" | "work">("browser");
  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages, events]);
  useEffect(() => () => abortRef.current?.abort(), []);
  useEffect(() => {
    const starter = window.sessionStorage.getItem("chiro.starter-prompt");
    if (starter) { setInput(starter); window.sessionStorage.removeItem("chiro.starter-prompt"); }
    const reset = () => { abortRef.current?.abort(); setInput(""); setMessages([]); setEvents([]); setError(""); setWorkTab("browser"); };
    window.addEventListener("chiro:new-task", reset);
    return () => window.removeEventListener("chiro:new-task", reset);
  }, []);

  const submit = async (event?: FormEvent) => {
    event?.preventDefault();
    const prompt = input.trim();
    if (!prompt || running) return;
    setInput(""); setError(""); setEvents([]); setRunning(true); setWorkTab("work");
    const userId = `user-${Date.now()}`; const assistantId = `assistant-${Date.now()}`;
    setMessages((current) => [...current, { id: userId, role: "user", content: prompt }, { id: assistantId, role: "assistant", content: "" }]);
    const controller = new AbortController(); abortRef.current = controller;
    try {
      await executeQuery(prompt, (next) => {
        setEvents((current) => [...current, next]);
        if (next.node === "error") {
          setError(asText(next.data.message, "The query stream reported an error."));
          setMessages((current) => current.map((message) => message.id === assistantId ? { ...message, content: "This run ended with an error. Review the error details before trying again.", failed: true } : message));
          return;
        }
        const response = eventText(next);
        if (response) setMessages((current) => current.map((message) => message.id === assistantId ? { ...message, content: response, demo: demoMode } : message));
      }, controller.signal, demoMode);
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === "AbortError") {
        setMessages((current) => current.map((message) => message.id === assistantId ? { ...message, content: "Run cancelled." } : message));
      } else {
        const detail = cause instanceof Error ? cause.message : "Could not complete the query.";
        setError(detail);
        setMessages((current) => current.map((message) => message.id === assistantId ? { ...message, content: message.content || "This run stopped before a response was assembled. Review the error details before trying again.", failed: true } : message));
      }
    } finally { setRunning(false); abortRef.current = null; }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if ((event.metaKey || event.ctrlKey) && event.key === "Enter") void submit();
  };

  return <>
    <DemoBanner />
    <div className="chat-workspace chat-split-workbench">
      <section className="chat-main-column">
        {messages.length === 0 ? <div className="chat-welcome">
          <div className="welcome-orbit"><Sparkles size={22} /></div>
          <div className="eyebrow">CHIRO ORCHESTRATION</div>
          <h1>What should we<br /><span>work through?</span></h1>
          <p>Give Chiro a task. Watch the planner, router, and specialist agents work together.</p>
          <div className="suggestion-grid">
            <button onClick={() => setInput("Trace why a task failed verification and suggest the next debugging steps.")}><span className="suggestion-icon lavender"><GitBranch size={16} /></span><span><strong>Debug a pipeline run</strong><small>Trace failures and retries</small></span><ArrowRight size={15} /></button>
            <button onClick={() => setInput("Compare the registered models for a multi-step coding task and explain the best routing choice.")}><span className="suggestion-icon mint"><Boxes size={16} /></span><span><strong>Compare model routes</strong><small>Match capabilities to a task</small></span><ArrowRight size={15} /></button>
            <button onClick={() => setInput("Create a concise research brief with sources and a clear recommendation.")}><span className="suggestion-icon peach"><FileText size={16} /></span><span><strong>Build a research brief</strong><small>Plan, research, synthesize</small></span><ArrowRight size={15} /></button>
          </div>
        </div> : <div className="message-list">
          {messages.map((message) => <div className={`message-row ${message.role}`} key={message.id}>
            <div className={`message-avatar ${message.role === "assistant" ? "chiro-avatar" : "user-avatar"}`}>{message.role === "assistant" ? <img src="/chiro-mark.svg" alt="" /> : "Y"}</div>
            <div className="message-body"><div className="message-meta"><strong>{message.role === "assistant" ? "Chiro" : "You"}</strong>{message.role === "assistant" && (running && !message.content ? <span className="streaming-indicator"><LoaderCircle size={13} className="spin" /> Working</span> : message.failed ? <span className="sample-tag failed-tag">Run failed</span> : message.demo ? <span className="sample-tag">Preview simulation</span> : null)}</div>
              {message.content ? <div className={`assistant-copy ${message.failed ? "assistant-copy-error" : ""}`}>{message.content}</div> : message.role === "assistant" ? <div className="thinking-row"><span /><span /><span /> Chiro is coordinating the run…</div> : null}
            </div>
          </div>)}
          {error && <ErrorBanner message={error} />}
          <div ref={bottomRef} />
        </div>}
        {messages.length === 0 && error && <ErrorBanner message={error} />}
        <div className="composer-wrap">
          <form className="composer" onSubmit={(event) => void submit(event)}>
            <textarea value={input} onChange={(event) => setInput(event.target.value)} onKeyDown={handleKeyDown} placeholder="Ask Chiro to research, reason, or build…" rows={2} disabled={running} aria-label="Message Chiro" />
            <div className="composer-toolbar"><div className="composer-tools"><span className={`mode-chip ${demoMode ? "demo-mode" : ""}`}><Zap size={13} />{demoMode ? "Preview mode" : "Orchestrate"}<ChevronDown size={13} /></span><span className="composer-hint">{demoMode ? "Simulated run · no model calls" : "Multi-agent orchestration"}</span></div>
              <div className="composer-submit"><span className="shortcut-hint">Ctrl + Enter</span>{running ? <button type="button" className="stop-button" onClick={() => abortRef.current?.abort()}><StopCircle size={16} /> Stop run</button> : <button type="submit" className="send-button" disabled={!input.trim()} aria-label="Send to Chiro"><span>Run task</span><ArrowUp size={16} /></button>}</div>
            </div>
          </form>
          <div className="composer-footnote"><ShieldCheck size={13} /> Chiro shows the orchestration path and available run details.</div>
        </div>
      </section>
      <aside className="workbench-pane">
        <div className="workbench-pane-top"><div className="workbench-title"><span className="workbench-title-mark"><Globe2 size={15} /></span><span><strong>Workspace</strong><small>Browser & task tools</small></span></div><button className="icon-button" title="Workspace options"><MoreHorizontal size={17} /></button></div>
        <div className="workbench-tabs" role="tablist" aria-label="Work surface">
          <button role="tab" aria-selected={workTab === "browser"} className={workTab === "browser" ? "active" : ""} onClick={() => setWorkTab("browser")}><Globe2 size={14} /> Browser <span className="tab-status-dot" /></button>
          <button role="tab" aria-selected={workTab === "work"} className={workTab === "work" ? "active" : ""} onClick={() => setWorkTab("work")}><Activity size={14} /> Work {events.length > 0 && <span className="tab-count">{events.filter((event) => stageNames.includes(event.node as StageName)).length}/6</span>}</button>
        </div>
        <div className="workbench-pane-content" role="tabpanel">
          {workTab === "browser" ? <BrowserSurface /> : <RunInspector events={events} active={running} demoMode={demoMode} />}
        </div>
      </aside>
    </div>
  </>;
}

function BrowserSurface() {
  const [address, setAddress] = useState("");
  const [target, setTarget] = useState("");
  const [external, setExternal] = useState("");
  const navigateAddress = (event: FormEvent) => {
    event.preventDefault();
    const value = address.trim();
    if (!value) return;
    const isUrl = /^(https?:\/\/|www\.)/i.test(value) || (/^[a-z0-9.-]+\.[a-z]{2,}(\/.*)?$/i.test(value) && !value.includes(" "));
    let url = `https://duckduckgo.com/?q=${encodeURIComponent(value)}`;
    if (isUrl) {
      try { url = new URL(value.startsWith("http") ? value : `https://${value}`).toString(); }
      catch { url = `https://duckduckgo.com/?q=${encodeURIComponent(value)}`; }
    }
    setTarget(url);
    setExternal(url);
  };
  return <div className="browser-surface">
    <div className="browser-toolbar"><button className="browser-control" aria-label="Back" disabled><ArrowLeft size={14} /></button><button className="browser-control" aria-label="Forward" disabled><ArrowRight size={14} /></button><button className="browser-control" aria-label="Reload" onClick={() => { setTarget(""); setExternal(""); }}><RefreshCw size={13} /></button>
      <form className="browser-address-form" onSubmit={navigateAddress}><Search size={14} /><input value={address} onChange={(event) => setAddress(event.target.value)} placeholder="Search or enter a URL" aria-label="Search web or enter URL" /><button type="submit" aria-label="Open address"><ArrowRight size={14} /></button></form>
      {external && <a className="browser-control external-control" href={external} target="_blank" rel="noreferrer" title="Open in a new browser tab"><ExternalLink size={14} /></a>}
    </div>
    {target ? <div className="browser-page-state"><div className="browser-page-icon"><Globe2 size={24} /></div><span className="eyebrow">BROWSER CONNECTOR</span><h2>Search is ready to connect</h2><p>Chiro’s in-app browser/search backend is not connected yet. The query is ready, but results will appear here after you add the backend integration.</p><a href={target} target="_blank" rel="noreferrer" className="primary-button browser-open-link">Open live search in new tab <ExternalLink size={14} /></a><div className="browser-target"><span>Requested destination</span><code>{target}</code></div></div> : <div className="browser-empty-state"><span className="browser-empty-icon"><Search size={20} /></span><span className="eyebrow">CHIRO BROWSER</span><h2>Research alongside your task</h2><p>Searches, source pages, and browser activity will live in this pane once the Chiro search service is connected.</p><div className="browser-empty-steps"><span><i>1</i> Enter a search or URL</span><span><i>2</i> Open live results externally</span><span><i>3</i> Connect backend for in-pane work</span></div><div className="browser-connect-state"><span className="connection-dot" /><span><strong>In-app browser</strong><small>Backend service not configured</small></span><span className="browser-not-ready">NOT READY</span></div></div>}
  </div>;
}

function RunInspector({ events, active, demoMode }: { events: StreamEvent[]; active: boolean; demoMode: boolean }) {
  const latestByStage = useMemo(() => {
    const map = new Map<string, StreamEvent>();
    for (const event of events) map.set(event.node, event);
    return map;
  }, [events]);
  const current = [...events].reverse().find((event) => stageNames.includes(event.node as StageName));
  return <aside className="inspector-column">
    <div className="inspector-head"><div><span className="eyebrow">RUN INSPECTOR</span><h3>How it works</h3></div><button className="icon-button" title="Inspector options"><MoreHorizontal size={18} /></button></div>
    <div className="inspector-status"><span className={`status-orb ${active ? "is-active" : events.length ? "is-done" : ""}`}><Activity size={14} /></span><span><strong>{active ? "Run in progress" : events.length ? "Latest run" : "Ready for a run"}</strong><small>{current ? `Current stage · ${current.node}` : "Stage activity will appear here"}</small></span></div>
    {demoMode && events.length > 0 && <div className="inspector-demo-note"><Sparkles size={13} /> Simulated preview events</div>}
    {events.length ? <>
      <div className="inspector-section"><div className="section-title">PIPELINE STAGES <span>{stageNames.filter((stage) => latestByStage.has(stage)).length}/6</span></div>
        <div className="inspector-stage-list">{stageNames.map((stage, index) => {
          const item = latestByStage.get(stage); const failed = Boolean(item && stageFailed(item)); const completed = Boolean(item) && (!active || stage !== current?.node) && !failed; const isCurrent = active && stage === current?.node;
          return <div className={`inspector-stage ${isCurrent ? "current" : completed ? "complete" : failed ? "failed" : ""}`} key={stage}>
            <div className="stage-marker">{failed ? <CircleX size={12} /> : completed ? <Check size={11} /> : isCurrent ? <LoaderCircle size={12} className="spin" /> : <span>{index + 1}</span>}</div>
            <div className="stage-copy"><strong>{stage}</strong><small>{item ? failed ? "Quality gate failed" : summarizeStage(item) : "Waiting"}</small></div>
            {item && <span className="stage-check">{failed ? <CircleX size={14} /> : completed ? <CheckCircle2 size={14} /> : <Activity size={14} />}</span>}
          </div>;
        })}</div>
      </div>
      <div className="inspector-section model-insight"><div className="section-title">ROUTING</div>{routingSummary(events) ? <div className="route-card"><span className="route-icon"><Cpu size={15} /></span><span><strong>{routingSummary(events)}</strong><small>Selected by Chiro router</small></span></div> : <div className="subtle-note">Model assignment appears when the router event arrives.</div>}</div>
      <details className="inspector-raw"><summary><span>Event payloads</span><ChevronDown size={14} /></summary><div className="json-stack">{events.map((event, index) => <details key={`${event.node}-${index}`}><summary><span className="json-dot" />{event.node}<ChevronDown size={12} /></summary><pre>{JSON.stringify(event.data, null, 2)}</pre></details>)}</div></details>
    </> : <div className="inspector-empty"><div className="inspector-empty-icon"><Layers3 size={19} /></div><strong>Transparent by design</strong><p>Start a task to see model routing, stage output, verification, and available run metadata.</p><div className="inspector-mini-flow"><span>Plan</span><ArrowRight size={12} /><span>Route</span><ArrowRight size={12} /><span>Verify</span></div></div>}
    <div className="inspector-footer"><span className="secure-indicator"><ShieldCheck size={13} /> Secrets stay server-side</span><span>CHIRO / FLOW</span></div>
  </aside>;
}

function summarizeStage(event: StreamEvent) {
  if (event.node === "router") return routingSummary([event]) ?? "Models assigned";
  if (event.node === "planner") return `${asArray(event.data.subtasks).length || "Task"} planned`;
  if (event.node === "verifier" || event.node === "critic") return event.data.passed === false ? "Needs retry" : "Quality check received";
  if (event.node === "assembler") return "Final response ready";
  if (event.node === "executor") return "Subtask output received";
  return "Event received";
}

function stageFailed(event: StreamEvent) {
  const status = asText(event.data.status, "").toLowerCase();
  return event.data.passed === false || status === "failed" || status === "error" || event.data.error !== undefined;
}

function retryCountForStage(events: StreamEvent[], stage: StageName) {
  const stageEvents = events.filter((event) => event.node === stage);
  const explicit = Math.max(0, ...stageEvents.map((event) => asNumber(event.data.retry_count ?? event.data.retryCount ?? event.data.retries) ?? 0));
  if (stage !== "executor") return explicit;
  let failedGate = false;
  let inferred = 0;
  for (const event of events) {
    if ((event.node === "critic" || event.node === "verifier") && stageFailed(event)) failedGate = true;
    if (event.node === "executor" && failedGate) { inferred += 1; failedGate = false; }
  }
  return Math.max(explicit, inferred);
}

function routingSummary(events: StreamEvent[]) {
  const router = [...events].reverse().find((event) => event.node === "router");
  if (!router) return "";
  const assignments = asArray(router.data.model_assignments).map(asRecord);
  const model = assignments[0]?.model ?? assignments[0]?.model_id;
  if (typeof model === "string") return model;
  const fallback = router.data.selected_model ?? router.data.model;
  return typeof fallback === "string" ? fallback : "Routing complete";
}

function PipelinePage() {
  const { demoMode, health } = useBackend();
  const [query, setQuery] = useState("");
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [elapsed, setElapsed] = useState(0);
  const abortRef = useRef<AbortController | null>(null);
  useEffect(() => () => abortRef.current?.abort(), []);
  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(() => setElapsed((time) => time + 1), 1000);
    return () => window.clearInterval(timer);
  }, [running]);

  const run = async (event: FormEvent) => {
    event.preventDefault();
    if (!query.trim() || running) return;
    setEvents([]); setError(""); setElapsed(0); setRunning(true);
    const controller = new AbortController(); abortRef.current = controller;
    try {
      await executeQuery(query.trim(), (next) => {
        setEvents((current) => [...current, next]);
        if (next.node === "error") setError(asText(next.data.message, "Pipeline returned an error."));
      }, controller.signal, demoMode);
    } catch (cause) {
      if (!(cause instanceof DOMException && cause.name === "AbortError")) setError(cause instanceof Error ? cause.message : "Pipeline run failed.");
    } finally { setRunning(false); abortRef.current = null; }
  };

  const eventByStage = new Map(events.map((event) => [event.node, event]));
  const activeNode = [...events].reverse().find((event) => stageNames.includes(event.node as StageName))?.node;
  const assembler = eventByStage.get("assembler");
  const response = assembler ? eventText(assembler) : undefined;
  return <div className="page-stack">
    <DemoBanner />
    <PageHeading eyebrow="EXECUTION TRACE" title="Pipeline" subtitle="Follow each orchestration stage as Chiro plans, routes, executes, and verifies a task." right={<span className={`live-badge ${running ? "is-running" : demoMode ? "is-preview" : health.connected ? "is-ready" : "is-offline"}`}><span />{running ? (demoMode ? "PREVIEW RUN" : "LIVE TRACE") : demoMode ? "PREVIEW TRACE" : health.connected ? "FASTAPI READY" : "API OFFLINE"}</span>} />
    <form className="pipeline-runner" onSubmit={(event) => void run(event)}>
      <div className="runner-input-icon"><Command size={17} /></div>
      <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Enter a task to trace through the pipeline…" disabled={running} aria-label="Pipeline query" />
      {running ? <button type="button" className="stop-button" onClick={() => abortRef.current?.abort()}><Square size={14} fill="currentColor" /> Stop</button> : <button className="primary-button" type="submit" disabled={!query.trim()}><Play size={14} fill="currentColor" /> Run pipeline</button>}
    </form>
    <div className="trace-meta"><span><Activity size={14} />{running ? "Execution in progress" : events.length ? "Run trace" : "Ready to trace"}</span><span><Clock3 size={14} />{elapsed > 0 ? `${elapsed}s elapsed` : "Timing appears during a run"}</span><span className={demoMode || !health.connected ? "text-amber" : ""}>{demoMode ? <><Sparkles size={13} /> Preview simulation</> : health.connected ? <><Radio size={13} /> {running ? "FastAPI stream" : "FastAPI ready · idle"}</> : <><Circle size={12} /> FastAPI offline</>}</span></div>
    {error && <ErrorBanner message={error} />}
    <div className="pipeline-canvas"><div className="pipeline-rail" />{stageNames.map((stage, index) => {
      const item = eventByStage.get(stage); const stageEvents = events.filter((event) => event.node === stage); const retries = retryCountForStage(events, stage); const active = running && activeNode === stage; const done = Boolean(item) && !active;
      const failed = Boolean(item && stageFailed(item));
      return <div className={`pipeline-stage-card ${active ? "active" : ""} ${done ? "complete" : ""} ${failed ? "failed" : ""}`} key={stage}>
        <div className="pipeline-stage-top"><div className={`pipeline-stage-icon ${active ? "" : done ? "done" : ""}`}>{done && !failed ? <Check size={16} /> : active ? <LoaderCircle size={16} className="spin" /> : <StageIcon stage={stage} />}</div><span className={`stage-status ${done ? (failed ? "failed" : "complete") : active ? "active" : "waiting"}`}>{failed ? "Needs review" : done ? "Completed" : active ? "Running" : "Waiting"}</span></div>
        <div className="pipeline-stage-label"><span>0{index + 1}</span><h3>{stage}</h3></div>
        <p>{item ? summarizeStage(item) : stageDescriptions[stage]}</p>
        {item && <div className="stage-data-preview">{stagePreview(item)}</div>}
        {retries > 0 && <span className="retry-badge">↻ retried {retries}x</span>}
        {item && <details className="stage-details"><summary>View details · {stageEvents.length} event{stageEvents.length === 1 ? "" : "s"} <ChevronDown size={13} /></summary><div className="stage-event-stack">{stageEvents.map((stageEvent, attempt) => <div className="stage-event-item" key={`${stageEvent.node}-${stageEvent.receivedAt}-${attempt}`}><strong>{stageEvents.length > 1 ? `Event ${attempt + 1}` : "Latest payload"}</strong><pre>{JSON.stringify(stageEvent.data, null, 2)}</pre></div>)}</div></details>}
        <div className="stage-card-footer">{item ? <span><CheckCircle2 size={13} /> Event received</span> : <span><Circle size={12} /> Awaiting event</span>}</div>
      </div>;
    })}</div>
    {response && <section className="pipeline-response"><div className="response-title"><Sparkles size={17} /><div><strong>Assembler output</strong><small>Final response from the run</small></div><span className="sample-tag">{demoMode ? "Preview simulation" : "Completed"}</span></div><p>{response}</p></section>}
    {!events.length && <div className="pipeline-empty"><GitBranch size={18} /><span>Submit a query to see real-time stage events and retry behavior.</span></div>}
  </div>;
}

const stageDescriptions: Record<StageName, string> = {
  planner: "Breaks the request into dependent subtasks.",
  router: "Matches each subtask to a capable model.",
  executor: "Runs subtasks with the selected agents.",
  critic: "Reviews outputs against quality criteria.",
  verifier: "Checks confidence and completion gates.",
  assembler: "Combines approved work into a response.",
};

function StageIcon({ stage }: { stage: string }) {
  const iconProps = { size: 16, strokeWidth: 1.8 };
  if (stage === "planner") return <Sparkles {...iconProps} />;
  if (stage === "router") return <GitBranch {...iconProps} />;
  if (stage === "executor") return <Zap {...iconProps} />;
  if (stage === "critic") return <Search {...iconProps} />;
  if (stage === "verifier") return <ShieldCheck {...iconProps} />;
  return <Layers3 {...iconProps} />;
}

function stagePreview(event: StreamEvent) {
  if (event.node === "router") return routingSummary([event]) || "Model assignment received";
  if (event.node === "planner") return `${asArray(event.data.subtasks).length || "Task"} subtask plan`;
  if (event.node === "assembler") return "Final response assembled";
  if (event.node === "critic" || event.node === "verifier") return event.data.passed === false ? "Quality gate not passed" : "Quality gate response received";
  return "Execution event received";
}

function ModelsPage() {
  const { demoMode } = useBackend();
  const [models, setModels] = useState<ModelRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [expanded, setExpanded] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController(); setLoading(true); setError("");
    void loadModels(demoMode, controller.signal).then(setModels).catch((cause) => setError(cause instanceof Error ? cause.message : "Could not load models.")).finally(() => setLoading(false));
    return () => controller.abort();
  }, [demoMode, reload]);
  const visibleModels = models.filter((model) => {
    const matchesSearch = `${model.id} ${model.provider} ${model.role}`.toLowerCase().includes(search.toLowerCase());
    const matchesFilter = filter === "all" || (filter === "local" && !model.isApi) || (filter === "api" && model.isApi) || (filter === "loaded" && model.loaded);
    return matchesSearch && matchesFilter;
  });
  const loadedCount = models.filter((model) => model.loaded).length;
  const apiCount = models.filter((model) => model.isApi).length;
  return <div className="page-stack">
    <DemoBanner />
    <PageHeading eyebrow="MODEL REGISTRY" title="Models" subtitle="See which models Chiro can route to, what they’re good at, and whether they’re available." right={<button className="secondary-button" onClick={() => setReload((value) => value + 1)}><RefreshCw size={14} /> Refresh</button>} />
    <div className="metric-strip three-metrics"><MetricTile label="Registered models" value={loading ? "—" : String(models.length).padStart(2, "0")} icon={<Boxes size={17} />} /><MetricTile label="Currently loaded" value={loading ? "—" : String(loadedCount).padStart(2, "0")} icon={<Cpu size={17} />} accent="green" /><MetricTile label="Cloud providers" value={loading ? "—" : String(apiCount).padStart(2, "0")} icon={<Radio size={17} />} accent="violet" /></div>
    <div className="section-toolbar"><div><h2>Model inventory</h2><p>{demoMode ? "Example registry · not live backend data" : "Live model registry from FastAPI"}</p></div><div className="table-controls"><label className="search-input"><Search size={15} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search models" /></label><select value={filter} onChange={(event) => setFilter(event.target.value)} aria-label="Filter models"><option value="all">All models</option><option value="local">Local</option><option value="api">Cloud API</option><option value="loaded">Loaded</option></select></div></div>
    {error && <ErrorBanner message={error} onRetry={() => setReload((value) => value + 1)} />}
    {loading ? <div className="loading-panel"><LoaderCircle className="spin" size={20} /> Loading model registry…</div> : !visibleModels.length ? <EmptyState icon={<Boxes size={21} />} title="No models found" body={models.length ? "Try another search or filter." : "The backend did not return a model registry."} /> : <div className="model-list">{visibleModels.map((model) => <article className={`model-card ${expanded === model.id ? "expanded" : ""}`} key={model.id}>
      <button className="model-card-main" onClick={() => setExpanded(expanded === model.id ? null : model.id)} aria-expanded={expanded === model.id}>
        <span className={`model-logo ${model.isApi ? "cloud" : "local"}`}>{model.isApi ? <Radio size={18} /> : <Cpu size={18} />}</span>
        <span className="model-ident"><strong>{model.id}</strong><small>{model.provider} <span className="dot-separator">·</span> {model.role} model</small></span>
        <span className={`availability ${model.loaded ? "loaded" : "idle"}`}><span />{model.isApi ? "Cloud API" : model.loaded ? "Loaded" : "Idle"}</span>
        <span className="model-stat"><small>Context</small><strong>{model.contextLength ? `${(model.contextLength / 1000).toFixed(model.contextLength >= 10000 ? 0 : 1)}k` : "—"}</strong></span>
        <span className="model-stat"><small>Latency</small><strong>{model.avgLatencyMs ? `${model.avgLatencyMs} ms` : "—"}</strong></span>
        <span className="model-expand">{expanded === model.id ? <ChevronDown size={17} /> : <ChevronRight size={17} />}</span>
      </button>
      {expanded === model.id && <div className="model-expanded-content">
        <div className="model-detail-grid"><div className="model-detail"><small>Runtime</small><strong>{model.backend}</strong></div><div className="model-detail"><small>Role hint</small><strong>{model.role}</strong></div><div className="model-detail"><small>Cost / 1k tokens</small><strong>{model.costPer1k === undefined ? "—" : `$${model.costPer1k.toFixed(4)}`}</strong></div><div className="model-detail"><small>VRAM estimate</small><strong>{model.vramGb === undefined ? "—" : `${model.vramGb} GB`}</strong></div><div className="model-detail"><small>Routing status</small><strong>{model.routingExcluded ? "Temporarily excluded" : "Eligible"}</strong></div></div>
        <div className="capability-head"><strong>Capability profile</strong><span>Scores returned by the registry</span></div>
        {Object.keys(model.capabilities).length ? <div className="capability-grid">{Object.entries(model.capabilities).map(([name, score]) => <div className="capability-row" key={name}><span>{name.replaceAll("_", " ")}</span><div className="capability-track"><i style={{ width: `${Math.max(0, Math.min(100, score * 100))}%` }} /></div><strong>{score.toFixed(2)}</strong></div>)}</div> : <div className="subtle-note">No capability scores were returned for this model.</div>}
      </div>}
    </article>)}</div>}
  </div>;
}

function MemoryPage() {
  const { demoMode } = useBackend();
  const [stats, setStats] = useState<JsonRecord>({});
  const [history, setHistory] = useState<HistoryRecord[]>([]);
  const [limit, setLimit] = useState(20);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController(); setLoading(true); setError("");
    void Promise.all([loadMemoryStats(demoMode, controller.signal), loadHistory(limit, demoMode, controller.signal)]).then(([nextStats, nextHistory]) => { setStats(nextStats); setHistory(nextHistory); }).catch((cause) => setError(cause instanceof Error ? cause.message : "Could not load memory data.")).finally(() => setLoading(false));
    return () => controller.abort();
  }, [demoMode, limit, reload]);
  const recordCount = firstStat(stats, ["total_records", "records", "count"]);
  const passRate = firstStat(stats, ["pass_rate", "overall_pass_rate", "success_rate"]);
  const embedder = firstStat(stats, ["embedding_model", "embedder"]);
  const collection = firstStat(stats, ["collection", "collection_name"]);
  return <div className="page-stack">
    <DemoBanner />
    <PageHeading eyebrow="SEMANTIC MEMORY" title="Memory" subtitle="A view into the outcomes Chiro has stored and the patterns behind its runs." right={<button className="secondary-button" onClick={() => setReload((value) => value + 1)}><RefreshCw size={14} /> Refresh</button>} />
    <div className="metric-strip memory-metrics"><MetricTile label="Stored records" value={loading ? "—" : displayValue(recordCount)} detail="Task outcomes" icon={<Database size={17} />} /><MetricTile label="Overall pass rate" value={loading ? "—" : formatPercent(passRate)} detail="Critic & validation" icon={<BadgeCheck size={17} />} accent="green" /><MetricTile label="Embedding model" value={loading ? "—" : asText(embedder)} detail={collection ? `Collection · ${asText(collection)}` : "Semantic memory"} icon={<BrainCircuit size={17} />} accent="violet" /></div>
    <div className="section-toolbar history-toolbar"><div><h2>Execution history</h2><p>{demoMode ? "Sample runs · not connected to Chiro memory" : "Recent records from the Chiro backend"}</p></div><label className="records-select">Show <select value={limit} onChange={(event) => setLimit(Number(event.target.value))}><option value={5}>5</option><option value={10}>10</option><option value={20}>20</option><option value={50}>50</option><option value={100}>100</option></select> records <ChevronDown size={13} /></label></div>
    {error && <ErrorBanner message={error} onRetry={() => setReload((value) => value + 1)} />}
    {loading ? <div className="loading-panel"><LoaderCircle className="spin" size={20} /> Loading memory records…</div> : !history.length ? <EmptyState icon={<BrainCircuit size={22} />} title="No history yet" body="When Chiro stores task outcomes, they’ll appear here." /> : <div className="history-list">{history.map((item) => <article className="history-card" key={item.id}>
      <button className="history-card-main" onClick={() => setExpanded(expanded === item.id ? null : item.id)} aria-expanded={expanded === item.id}>
        <span className={`history-result ${item.passed === true ? "passed" : item.passed === false ? "failed" : "unknown"}`}>{item.passed === true ? <CheckCircle2 size={17} /> : item.passed === false ? <CircleX size={17} /> : <Circle size={16} />}</span>
        <span className="history-description"><strong>{item.description}</strong><small>{item.modelUsed}{item.createdAt ? ` · ${item.createdAt}` : ""}</small></span>
        <span className="history-confidence"><small>CONFIDENCE</small><strong>{item.confidence === undefined ? "—" : `${Math.round(item.confidence * 100)}%`}</strong></span>
        <span className={`history-status ${item.passed === true ? "passed" : item.passed === false ? "failed" : "unknown"}`}>{item.passed === true ? "Passed" : item.passed === false ? "Failed" : "Unknown"}</span>
        {expanded === item.id ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
      </button>
      {expanded === item.id && <div className="history-details"><div><small>Record ID</small><strong>{item.id}</strong></div><div><small>Model used</small><strong>{item.modelUsed}</strong></div><div><small>Confidence</small><strong>{item.confidence === undefined ? "Not supplied" : item.confidence.toFixed(2)}</strong></div><details><summary>Raw record <ChevronDown size={12} /></summary><pre>{JSON.stringify(item.raw, null, 2)}</pre></details></div>}
    </article>)}</div>}
  </div>;
}

function firstStat(record: JsonRecord, keys: string[]) {
  for (const key of keys) if (record[key] !== undefined && record[key] !== null) return record[key];
  return undefined;
}

function formatPercent(value: unknown) {
  const number = asNumber(value);
  if (number === undefined) return "—";
  return `${Math.round((number <= 1 ? number * 100 : number))}%`;
}

function SettingsPage() {
  const { demoMode } = useBackend();
  const [config, setConfig] = useState<JsonRecord>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController(); setLoading(true); setError("");
    void loadConfig(demoMode, controller.signal).then(setConfig).catch((cause) => setError(cause instanceof Error ? cause.message : "Could not load configuration.")).finally(() => setLoading(false));
    return () => controller.abort();
  }, [demoMode, reload]);
  const environment = firstStat(config, ["environment_status", "env_status", "environment", "api_keys"]);
  const thresholds = firstStat(config, ["thresholds", "routing", "policies"]);
  const tools = firstStat(config, ["tools", "registered_tools"]);
  const registry = firstStat(config, ["model_registry", "models", "registry"]);
  const envEntries = Object.entries(asRecord(environment));
  return <div className="page-stack">
    <DemoBanner />
    <PageHeading eyebrow="SYSTEM CONTROL" title="Settings" subtitle="Inspect configuration, environment status, thresholds, tools, and the model registry." right={<button className="secondary-button" onClick={() => setReload((value) => value + 1)}><RefreshCw size={14} /> Refresh</button>} />
    {error && <ErrorBanner message={error} onRetry={() => setReload((value) => value + 1)} />}
    <div className="settings-note"><ShieldCheck size={17} /><span><strong>Secrets are protected.</strong> Key values are never rendered. The documented backend exposes `GET /config` only, so configuration below is read-only until an update endpoint is available.</span><span className="read-only-tag">READ ONLY</span></div>
    {loading ? <div className="loading-panel"><LoaderCircle className="spin" size={20} /> Loading configuration…</div> : <div className="settings-grid">
      <section className="settings-card environment-card"><div className="settings-card-head"><span className="settings-icon mint"><ShieldCheck size={17} /></span><div><h2>Environment</h2><p>Configured status only · secret values hidden</p></div></div>
        {envEntries.length ? <div className="env-list">{envEntries.map(([key, value]) => {
          const item = asRecord(value); const configured = typeof value === "boolean" ? value : item.configured === true || item.set === true || (typeof value === "string" && !["not set", "unset", "missing", "not configured"].includes(value.toLowerCase()));
          return <div className="env-row" key={key}><code>{key}</code><span className={`env-status ${configured ? "set" : "unset"}`}><span />{configured ? "Configured" : "Not set"}</span></div>;
        })}</div> : <EmptyState icon={<ShieldCheck size={18} />} title="No environment status" body="The backend did not return environment-variable status." />}
      </section>
      <section className="settings-card"><div className="settings-card-head"><span className="settings-icon lavender"><Gauge size={17} /></span><div><h2>Thresholds & policies</h2><p>Routing and quality gate configuration</p></div></div><ConfigTree value={thresholds} emptyText="No threshold information was returned." /></section>
      <section className="settings-card"><div className="settings-card-head"><span className="settings-icon peach"><Zap size={17} /></span><div><h2>Registered tools</h2><p>Tools available to agent execution</p></div></div><ConfigTree value={tools} emptyText="No tools were returned by the backend." /></section>
      <section className="settings-card"><div className="settings-card-head"><span className="settings-icon blue"><Boxes size={17} /></span><div><h2>Model registry</h2><p>Raw model definitions from configuration</p></div></div><ConfigTree value={registry} emptyText="No model registry configuration was returned." /></section>
    </div>}
    {demoMode && <div className="settings-footnote"><Sparkles size={14} /> These are example statuses and configuration values, not readings from your backend.</div>}
  </div>;
}

function ConfigTree({ value, emptyText }: { value: unknown; emptyText: string }) {
  if (value === undefined || value === null || (Array.isArray(value) && value.length === 0) || (typeof value === "object" && !Array.isArray(value) && Object.keys(value as object).length === 0)) {
    return <div className="config-empty">{emptyText}</div>;
  }
  return <div className="config-tree">{Array.isArray(value) ? value.map((item, index) => <ConfigNode key={index} name={`Item ${index + 1}`} value={item} depth={0} />) : Object.entries(asRecord(value)).map(([key, child]) => <ConfigNode key={key} name={key} value={child} depth={0} />)}</div>;
}

function ConfigNode({ name, value, depth }: { name: string; value: unknown; depth: number }) {
  const record = asRecord(value); const array = asArray(value); const nested = (value !== null && typeof value === "object");
  if (nested) return <details className={`config-node depth-${Math.min(depth, 2)}`} open={depth === 0}>
    <summary><span className="config-node-caret"><ChevronRight size={13} /></span><span>{name.replaceAll("_", " ")}</span><small>{Array.isArray(value) ? `${array.length} items` : `${Object.keys(record).length} fields`}</small></summary>
    <div className="config-children">{Array.isArray(value) ? array.map((child, index) => <ConfigNode key={index} name={`Item ${index + 1}`} value={child} depth={depth + 1} />) : Object.entries(record).map(([key, child]) => <ConfigNode key={key} name={key} value={child} depth={depth + 1} />)}</div>
  </details>;
  return <div className="config-leaf"><span>{name.replaceAll("_", " ")}</span><strong>{displayValue(value)}</strong></div>;
}

function MetricTile({ label, value, detail, icon, accent = "blue" }: { label: string; value: string; detail?: string; icon: ReactNode; accent?: string }) {
  return <div className="metric-tile"><span className={`metric-icon ${accent}`}>{icon}</span><span className="metric-label">{label}</span><strong className="metric-value">{value}</strong>{detail && <small className="metric-detail">{detail}</small>}</div>;
}

function NotFoundPage() {
  return <div className="page-stack"><PageHeading eyebrow="CHIRO WORKSPACE" title="Page not found" subtitle="This workspace route does not exist." /><Link className="primary-button inline-button" to="/"><ArrowLeft size={15} /> Back to Chat</Link></div>;
}

export default App;
