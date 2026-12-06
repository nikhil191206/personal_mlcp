import { useCallback, useEffect, useRef, useState } from "react";
import { Link as Go } from "react-router-dom";
import { api } from "../api.js";
import { safeUrl } from "../lib.js";
import { Hero, Link, Section, Tag } from "../ui.jsx";

// "Find more sources": the cost is shown before the click, and nothing is added until someone clicks Add.
const TIERS = { 1: "Government", 2: "Competitor", 3: "Trade magazine", 4: "Business news", 5: "Other website" };

export default function FindSources() {
  const [credits, setCredits] = useState(null);
  const [view, setView] = useState({ state: "idle", shortlist: null, error: null });
  const [error, setError] = useState(null);
  const [name, setName] = useState(() => localStorage.getItem("scout-name") || "");
  const [added, setAdded] = useState({});
  const [known, setKnown] = useState(new Set());
  const [done, setDone] = useState(null);
  const [busy, setBusy] = useState(null);
  const timer = useRef(null);

  const load = useCallback(async () => {
    try {
      const [c, s] = await Promise.all([api.searchCredits(), api.shortlist()]);
      setCredits(c); setView(s); setError(null);
      // Websites already on the Sources page (an earlier Add) keep showing as added. This list is slow to fetch,
      // so it loads after the page is already on screen.
      api.sources().then((src) => src && setKnown(new Set(Object.values(src).flat().map((r) => r.id)))).catch(() => {});
      return s.state;
    } catch (e) { setError(e.message); return "idle"; }
  }, []);

  const poll = useCallback(() => {
    clearTimeout(timer.current);
    timer.current = setTimeout(async () => { if ((await load()) === "running") poll(); }, 3000);
  }, [load]);

  useEffect(() => { load().then((s) => s === "running" && poll()); return () => clearTimeout(timer.current); }, [load, poll]);

  const start = async () => {
    setError(null);
    try { await api.findSources(); setView((v) => ({ ...v, state: "running", error: null })); poll(); }
    catch (e) { setError(e.message); }
  };

  const add = async (c) => {
    if (!name.trim()) { setError("Enter your name first, so the team knows who added it."); return; }
    localStorage.setItem("scout-name", name.trim());
    setBusy(c.candidate_id); setError(null);
    try {
      await api.addSource(c.candidate_id, name.trim());
      setAdded((a) => ({ ...a, [c.candidate_id]: true }));
      setDone(`${c.name} was added by ${name.trim()}.`);
    }
    catch (e) { setError(e.message); }
    setBusy(null);
  };

  const running = view.state === "running";
  const list = view.shortlist?.candidates || [];
  const notes = view.shortlist?.notes || [];
  let why = null;
  if (credits && !credits.can_find && !running) {
    why = !credits.search_enabled ? "Searching is switched off in the settings."
      : !credits.key_set ? "No search key is set yet. Ask the team to add it."
      : "There are not enough credits left for this search.";
  }

  return (
    <>
      <Hero kicker="Sources" title="Find more sources">
        Search for news websites we do not use yet. Each suggestion has been checked: it allows automated reading and its
        terms were read. Nothing is added until you click Add.
      </Hero>
      <Section>
        {error && <div className="banner error">{error}</div>}
        {done && <div className="banner ok">{done} You can see it on the <Go to="/sources">Sources page</Go>, under To confirm. It is used from the next run.</div>}
        {!credits && !error && <p className="muted">Loading…</p>}
        {credits && (
          <div className="card find-card">
            <h3>Search for new websites</h3>
            <p>This uses about <strong>{credits.find_cost} search credits</strong>. {credits.left_this_month} are left this month. Searches already made are reused for free.</p>
            {why && <p className="muted">{why}</p>}
            {running && <p>Searching and checking websites. This can take a few minutes.</p>}
            {view.state === "failed" && <p>{view.error}</p>}
            <button className="btn" disabled={running || !credits.can_find} onClick={start}>{running ? "Searching…" : "Find more sources"}</button>
          </div>
        )}

        {view.shortlist && !running && (
          <>
            <h2 className="sub-title">Suggestions</h2>
            {list.length > 0 && (
              <label className="field small">Your name{" "}
                <input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder="For example Ragini" />
              </label>
            )}
            {list.length === 0 && <p className="muted">No new website passed every check this time. {notes.join(" ")}</p>}
            <div className="list">
              {list.map((c) => (
                <article key={c.candidate_id} className="row">
                  <div className="row-main">
                    <div className="meta"><Tag>{TIERS[c.tier] || "Website"}</Tag><Tag tone="green">Allows automated reading</Tag></div>
                    <strong>{c.name}</strong>
                    <Link href={safeUrl(c.url)}>{c.url}</Link>
                    <p>Why: {c.why_wanted}.</p>
                    {c.sample_headline && <p className="muted">Example headline: {c.sample_headline}</p>}
                  </div>
                  <div className="row-actions">
                    {added[c.candidate_id] || known.has(`disc_${c.candidate_id}`)
                      ? <div><Tag tone="green">Added</Tag> <Go to="/sources">See it on Sources</Go></div>
                      : <button className="btn btn-outline" disabled={busy === c.candidate_id} onClick={() => add(c)}>{busy === c.candidate_id ? "Adding…" : "Add"}</button>}
                  </div>
                </article>
              ))}
            </div>
          </>
        )}
      </Section>
    </>
  );
}
