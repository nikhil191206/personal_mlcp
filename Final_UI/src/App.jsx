import { createContext, useContext, useEffect, useState } from "react";
import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { api, clearCache, onFresh } from "./api.js";
import { runLabel, useAsync } from "./lib.js";
import SearchBox from "./SearchBox.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import News from "./pages/News.jsx";
import Facts from "./pages/Facts.jsx";
import Blocked from "./pages/Blocked.jsx";
import FindSources from "./pages/FindSources.jsx";
import Sources from "./pages/Sources.jsx";
import Filters from "./pages/Filters.jsx";
import Companies from "./pages/Companies.jsx";
import Report from "./pages/Report.jsx";
import HowItWorks from "./pages/HowItWorks.jsx";
import Jobs from "./pages/v2/Jobs.jsx";
import NewScout from "./pages/v2/NewScout.jsx";
import JobDetail from "./pages/v2/JobDetail.jsx";

const Ctx = createContext(null);
export const useScout = () => useContext(Ctx);

// The menu, in order. Find sources opens from the Sources page.
const NAV = [
  ["/", "Home"], ["/news", "News"], ["/facts", "Facts"], ["/sources", "Sources"], ["/find-sources", "Find sources"], ["/companies", "Companies"], ["/startups", "Startups"], ["/filters", "Filters"],
  ["/report", "Reports"], ["/blocked", "Blocked"], ["/how-it-works", "How it works"],
];
const ROUTES = [
  ["/", Dashboard], ["/news", News], ["/companies", Companies], ["/report", Report], ["/blocked", Blocked],
  ["/facts", Facts], ["/sources", Sources], ["/filters", Filters], ["/find-sources", FindSources],
  ["/how-it-works", HowItWorks],
  ["/startups", Jobs], ["/startups/new", NewScout], ["/startups/:id", JobDetail],
];

export default function App() {
  const runs = useAsync(() => api.runs(), []);
  const [runId, setRunId] = useState(null);
  const [rerun, setRerun] = useState(null);
  const [version, setVersion] = useState(0);
  // Switch to another update of the results and remember the choice in this browser.
  const chooseRun = (id) => setRunId(id);

  // Open the requested run, else the newest run with at least 40 items. Newest first, stopping at the first match,
  // so the site does not download every old run before showing anything.
  useEffect(() => {
    if (!runs.data) return;
    const ids = [...(runs.data.runs || [])].sort((a, b) => b.localeCompare(a));
    const asked = new URLSearchParams(window.location.search).get("run");
    let alive = true;
    (async () => {
      let pick = ids.includes(asked) ? asked : null;
      for (const id of pick ? [] : ids) {
        const n = await api.run(id).then((r) => (r.items || []).length).catch(() => 0);
        if (n >= 40) { pick = id; break; }   // the full set; small updates have no company logos
      }
      if (alive) setRunId((cur) => cur || pick || ids[0] || null);
    })();
    return () => { alive = false; };
  }, [runs.data]);

  // Start loading what the other pages need while the first page is being read.
  useEffect(() => {
    if (!runId) return;
    api.facts().catch(() => {}); api.sources().catch(() => {}); api.companies(runId).catch(() => {});
    api.settings().catch(() => {});   // the Filters page
    const latest = runs.data?.latest;  // the Filters page shows the newest update's results
    if (latest && latest !== runId) { api.run(latest).catch(() => {}); api.companies(latest).catch(() => {}); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runId]);

  const envelope = useAsync(() => (runId ? api.run(runId) : Promise.resolve(null)), [runId]);

  // When newer data arrives after the saved copy was shown, refresh the page quietly once.
  useEffect(() => onFresh(() => { runs.reload(); envelope.reload(); setVersion((v) => v + 1); }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    []);

  // After a save the server reruns the pipeline; show its progress until it is idle again.
  const [hidden, setHidden] = useState(false);
  const pollRerun = () => { setHidden(false); setRerun({ state: "running" }); };
  useEffect(() => {
    if (!rerun || rerun.state === "idle" || rerun.state === "done" || rerun.state === "failed") return;
    const t = setInterval(() => api.rerun().then((r) => {
      setRerun(r);
      if (r.state === "done") {
        clearCache();
        runs.reload(); envelope.reload(); setVersion((v) => v + 1);
      }
    }).catch(() => {}), 4000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rerun]);

  // The "updated" message goes away by itself; the others can be closed with the x.
  useEffect(() => {
    if (rerun?.state !== "done") return;
    const t = setTimeout(() => setHidden(true), 6000);
    return () => clearTimeout(t);
  }, [rerun]);

  return (
    <Ctx.Provider value={{ runId, envelope, pollRerun, chooseRun, runs }}>
      <header className="header">
        <div className="wrap header-row">
          <a className="logo" href="/" aria-label="Atlas Copco Group"><img src="/atlas-copco-group-logo.png" alt="Atlas Copco Group" /></a>
          <nav className="nav" aria-label="Main">
            {NAV.map(([to, label]) => <NavLink key={to} to={to} end={to === "/"}>{label}</NavLink>)}
          </nav>
          <SearchBox />
        </div>
      </header>      {rerun && rerun.state !== "idle" && !hidden && (
        <div className={`status ${rerun.state}`}>
          {rerun.state === "running" && `Your changes are saved. The results are updating${rerun.total ? ` (${rerun.n} of ${rerun.total} sources checked)` : ""} and will be ready in about 20 minutes.`}
          {rerun.state === "done" && "The results are updated."}
          {rerun.state === "failed" && "The update did not finish. Please contact the project team."}
          <button className="status-close" onClick={() => setHidden(true)} aria-label="Close this message" title="Close">×</button>
        </div>
      )}
      <main>
        {runs.error ? <div className="wrap"><div className="banner error">{runs.error.message}</div></div> : (
          <Routes key={version}>
            {ROUTES.map(([to, Page]) => <Route key={to} path={to} element={<Page />} />)}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        )}
      </main>
      <footer className="footer">
        <div className="wrap footer-grid">
          <div>
            <img src="/atlas-copco-group-logo.png" alt="Atlas Copco Group" />
            <p>Market &amp; Technology Scout for Compressor Technique. Only public web pages are read, and every fact links back to its source.</p>
          </div>
          <div>
            <h4>Explore</h4>
            {NAV.map(([to, label]) => <NavLink key={to} to={to} end={to === "/"}>{label}</NavLink>)}
          </div>
          <div>
            <h4>About this tool</h4>
            <p>Sources are proposed by the scout and approved by Atlas Copco. Facts are checked by rules and reviewed by people.</p>
          </div>
        </div>
        <div className="wrap footer-base"><span>Prepared for Atlas Copco by Group 8, Vishwakarma Institute of Technology, Pune.</span></div>
      </footer>
    </Ctx.Provider>
  );
}
