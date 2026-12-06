import { Suspense, createContext, lazy, useCallback, useContext, useEffect, useRef, useState } from "react";
import { NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { api } from "./api.js";
import { runLabel, useAsync } from "./lib.js";
import { Drawer, Loading } from "./components/ui.jsx";
import {
  IconCompanies, IconFacts, IconFilters, IconMenu, IconMoon, IconOverview, IconReport, IconSearch, IconSources, IconSun,
} from "./components/icons.jsx";

// Each page is its own file, loaded the first time it is opened, so the first screen loads faster.
const Overview = lazy(() => import("./pages/Overview.jsx"));
const Search = lazy(() => import("./pages/Search.jsx"));
const Facts = lazy(() => import("./pages/Facts.jsx"));
const Sources = lazy(() => import("./pages/Sources.jsx"));
const Filters = lazy(() => import("./pages/Filters.jsx"));
const Report = lazy(() => import("./pages/Report.jsx"));
const Companies = lazy(() => import("./pages/Companies.jsx"));
const Blocked = lazy(() => import("./pages/Blocked.jsx"));
const FindSources = lazy(() => import("./pages/FindSources.jsx"));

const ScoutContext = createContext(null);
export const useScout = () => useContext(ScoutContext);

// The menu, in groups. The order follows the work: look at the findings, review them, then take the report.
const GROUPS = [
  { label: "Insights", pages: [
    { path: "/", label: "Overview", icon: IconOverview, Page: Overview },
    { path: "/search", label: "Search", icon: IconSearch, Page: Search },
    { path: "/companies", label: "Companies", icon: IconCompanies, Page: Companies },
  ] },
  { label: "Review", pages: [
    { path: "/facts", label: "Facts", icon: IconFacts, Page: Facts },
    { path: "/sources", label: "Sources", icon: IconSources, Page: Sources },
    { path: "/blocked", label: "Blocked", icon: IconCompanies, Page: Blocked },
    { path: "/find-sources", label: "Find more sources", icon: IconSearch, Page: FindSources },
  ] },
  { label: "Output", pages: [
    { path: "/report", label: "Report", icon: IconReport, Page: Report },
    { path: "/filters", label: "Filters", icon: IconFilters, Page: Filters },
  ] },
];
const PAGES = GROUPS.flatMap((g) => g.pages);

function useTheme() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || "dark");
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("scoutTheme", theme); } catch { /* private mode: the toggle still works */ }
  }, [theme]);
  return [theme, () => setTheme((t) => (t === "dark" ? "light" : "dark"))];
}

/** Polls the rerun status every 3 s; when a run finishes, refreshes the run list and selects the new run. */
function useRerun(onDone) {
  const [status, setStatus] = useState({ state: "idle" });
  const last = useRef("idle");
  const poll = useCallback(async () => {
    try {
      const s = await api.rerun();
      if (last.current === "running" && s.state !== "running") onDone(s);
      last.current = s.state;
      setStatus(s);
    } catch { /* the API being down is shown elsewhere */ }
  }, [onDone]);
  useEffect(() => {
    poll();
    const t = setInterval(poll, 3000);
    return () => clearInterval(t);
  }, [poll]);
  return [status, poll];
}

function ClientLogo() {
  const [src, setSrc] = useState("/atlas_copco_logo.svg");
  if (!src) return <span>Prepared for Atlas Copco</span>;
  return <img src={src} alt="Atlas Copco" onError={() => setSrc(src.endsWith(".svg") ? "/atlas_copco_logo.png" : null)} />;
}

function Brand() {
  return (
    <div className="brand">
      <div className="mark" aria-hidden>MS</div>
      <div>
        <div className="name">Market Scout</div>
        <div className="tag">Compressor market intelligence</div>
      </div>
    </div>
  );
}

const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);

/** Opens Search and puts the cursor in its box (from the sidebar button or Cmd/Ctrl + K anywhere). */
function useOpenSearch() {
  const navigate = useNavigate();
  return useCallback(() => {
    navigate("/search");
    setTimeout(() => document.getElementById("search-input")?.focus(), 60);
  }, [navigate]);
}

function SearchButton({ onOpen }) {
  return (
    <button className="side-search" onClick={onOpen} aria-label="Search the findings">
      <IconSearch /><span>Search findings</span><kbd>{isMac ? "⌘K" : "Ctrl K"}</kbd>
    </button>
  );
}

function NavGroups({ onNavigate }) {
  return (
    <nav className="nav" aria-label="Main">
      {GROUPS.map((g) => (
        <div key={g.label} className="nav-group">
          <div className="nav-label">{g.label}</div>
          {g.pages.map(({ path, label, icon: Icon }) => (
            <NavLink key={path} to={path} end={path === "/"} onClick={onNavigate}><Icon />{label}</NavLink>
          ))}
        </div>
      ))}
    </nav>
  );
}

function Sidebar({ health, onSearch }) {
  return (
    <aside className="sidebar">
      <Brand />
      <SearchButton onOpen={onSearch} />
      <NavGroups />
      <div className="spacer" />
      <div className="side-foot">
        <div className="client"><ClientLogo /></div>
        <div className="side-row">
          <span>Data folder</span>
          {health?.demo_folders ? <span className="pill warn">Live demo</span> : <span className="mono">{health?.prefix || "..."}</span>}
        </div>
      </div>
    </aside>
  );
}

function RunStatus({ rerun }) {
  if (rerun.state === "running") {
    const pct = rerun.total ? Math.round((rerun.n / rerun.total) * 100) : 0;
    return (
      <div className="run-status" role="status" title={`Source ${rerun.n} of ${rerun.total || "?"} · ${rerun.reason || ""}`}>
        <span className="dot live" aria-hidden />
        <span>Run in progress {pct}%</span>
        <span className="bar" aria-hidden><span style={{ width: `${pct}%` }} /></span>
      </div>
    );
  }
  if (rerun.state === "failed") return <div className="run-status failed" role="alert"><span className="dot" aria-hidden />Last run failed (exit {rerun.exit_code})</div>;
  return null;
}

function RunPicker() {
  const { runs, runId, setRunId } = useScout();
  if (!runs.length) return null;
  return (
    <label className="run-picker">
      <span>Run</span>
      <select className="input" value={runId || ""} onChange={(e) => setRunId(e.target.value)} aria-label="Choose a run">
        {runs.map((r, i) => <option key={r} value={r}>{runLabel(r)}{i === 0 ? " (latest)" : ""}</option>)}
      </select>
    </label>
  );
}

export default function App() {
  const [theme, toggleTheme] = useTheme();
  const [runId, setRunId] = useState(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const health = useAsync(() => api.health(), []);
  const runsState = useAsync(() => api.runs(), []);
  const runs = runsState.data?.runs || [];

  useEffect(() => {
    if (runsState.data && (!runId || !runs.includes(runId))) setRunId(runsState.data.latest);
  }, [runsState.data]); // eslint-disable-line react-hooks/exhaustive-deps

  const envelope = useAsync(() => (runId ? api.run(runId) : Promise.resolve(null)), [runId]);
  const reloadRuns = runsState.reload;
  const onRunDone = useCallback((s) => { if (s.state === "done") { setRunId(null); reloadRuns(); } }, [reloadRuns]);
  const [rerun, pollRerun] = useRerun(onRunDone);
  const location = useLocation();
  const page = PAGES.find((p) => (p.path === "/" ? location.pathname === "/" : location.pathname.startsWith(p.path)));
  const closeMenu = useCallback(() => setMenuOpen(false), []);
  const openSearch = useOpenSearch();

  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setMenuOpen(false); openSearch(); }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [openSearch]);

  useEffect(() => { window.scrollTo(0, 0); }, [location.pathname]);
  useEffect(() => { document.title = page ? `${page.label} · Market Scout` : "Market Scout"; }, [page]);

  const value = { runs, runId, setRunId, envelope, runsState, rerun, pollRerun, theme };
  return (
    <ScoutContext.Provider value={value}>
      <a className="skip-link" href="#content">Skip to content</a>
      <Sidebar health={health.data} onSearch={openSearch} />
      <Drawer open={menuOpen} onClose={closeMenu} side="left" label="Menu">
        <div className="mobile-menu">
          <Brand />
          <SearchButton onOpen={() => { closeMenu(); openSearch(); }} />
          <NavGroups onNavigate={closeMenu} />
        </div>
      </Drawer>
      <main className="main">
        <header className="topbar">
          <button className="icon-btn menu-btn" onClick={() => setMenuOpen(true)} aria-label="Open menu"><IconMenu /></button>
          <div className="crumb"><span className="crumb-home">Market Scout</span><span className="sep" aria-hidden>/</span><strong>{page?.label || "Page"}</strong></div>
          <div className="topbar-right">
            <RunStatus rerun={rerun} />
            <RunPicker />
            <button className="icon-btn" onClick={toggleTheme} aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
                    title={theme === "dark" ? "Light theme" : "Dark theme"}>
              {theme === "dark" ? <IconSun /> : <IconMoon />}
            </button>
          </div>
        </header>
        <div className="content" id="content">
          {runsState.error && <div className="banner error" role="alert">{runsState.error.message}
            {runsState.error.detail && <div className="detail">{runsState.error.detail}</div>}</div>}
          <Suspense fallback={<Loading />}>
            <Routes>
              {PAGES.map(({ path, Page }) => <Route key={path} path={path} element={<div className="page"><Page /></div>} />)}
              <Route path="*" element={<div className="page"><Overview /></div>} />
            </Routes>
          </Suspense>
        </div>
      </main>
    </ScoutContext.Provider>
  );
}
