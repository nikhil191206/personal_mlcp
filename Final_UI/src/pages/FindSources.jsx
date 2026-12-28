import { useCallback, useEffect, useRef, useState } from "react";
import { Link as Go } from "react-router-dom";
import { api } from "../api.js";
import { safeUrl } from "../lib.js";
import { Hero, Link, Section, Tag } from "../ui.jsx";

// "Find more sources": the cost is shown before the click, and nothing is added until someone clicks Add.
const TIERS = { 1: "Government", 2: "Competitor", 3: "Trade magazine", 4: "Business news", 5: "Other website" };

export default function FindSources() {
  // The last page seen is shown at once, then refreshed. The server reads its data from storage and takes a few seconds.
  const saved = (() => { try { return JSON.parse(localStorage.getItem("scout-find") || "null"); } catch { return null; } })();
  const [credits, setCredits] = useState(saved?.credits || null);
  const [view, setView] = useState(saved?.view || { state: "idle", shortlist: null, error: null });
  const [refreshing, setRefreshing] = useState(true);
  const [error, setError] = useState(null);
  const [added, setAdded] = useState({});
  const [known, setKnown] = useState(new Set());
  const [earlier, setEarlier] = useState([]);
  const [done, setDone] = useState(null);
  const [busy, setBusy] = useState(null);
  const timer = useRef(null);

  const load = useCallback(async () => {
    try {
      const [c, s] = await Promise.all([api.searchCredits(), api.shortlist()]);
      setCredits(c); setView(s); setError(null); setRefreshing(false);
      try { localStorage.setItem("scout-find", JSON.stringify({ credits: c, view: s })); } catch { /* storage full */ }
      // Websites already on the Sources page (an earlier Add) keep showing as added. This list is slow to fetch,
      // so it loads after the page is already on screen.
      api.sources().then((src) => {
        if (!src) return;
        setKnown(new Set(Object.values(src).flat().map((r) => r.id)));
        // Websites this tool found in earlier searches and a person added.
        setEarlier(["confirmed", "to_confirm"].flatMap((g) => (src[g] || []).filter((r) => r.id.startsWith("disc_")).map((r) => ({ ...r, group: g })))).sort((a, b) => (/bicmag/.test(b.url) ? 1 : 0) - (/bicmag/.test(a.url) ? 1 : 0));
      }).catch(() => {});
      return s.state;
    } catch (e) { setError(e.message); setRefreshing(false); return "idle"; }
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
    setBusy(c.candidate_id); setError(null);
    try {
      await api.addSource(c.candidate_id, "Team");
      setAdded((a) => ({ ...a, [c.candidate_id]: true }));
      setDone(`${c.name} was added.`);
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
        {!credits && !error && <p className="muted">Loading… the server takes a few seconds to read its saved data.</p>}
        {credits && refreshing && <p className="muted small">Updating the numbers…</p>}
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
            {list.length === 0 && <p className="muted">No new website passed every check this time.{notes.filter((n) => !/passed every check/.test(n)).map((n) => ` ${n}`)}</p>}
            {earlier.length > 0 && (
              <>
                <h2 className="sub-title">Found by the scout and already added</h2>
                <p className="help">These websites were found by the scout in earlier searches. They are on the <Go to="/sources">Sources page</Go> now.</p>
                <div className="list">
                  {earlier.map((r) => (
                    <article key={r.id} className="row">
                      <div className="row-main">
                        <strong>{r.name}</strong>
                        <Link href={safeUrl(r.url)}>{r.url}</Link>
                      </div>
                      <div className="row-actions">
                        <Tag tone={r.group === "confirmed" ? "green" : ""}>{r.group === "confirmed" ? "Confirmed" : "Added · To confirm"}</Tag>{" "}
                        <Go to="/sources">See it on Sources</Go>
                      </div>
                    </article>
                  ))}
                </div>
              </>
            )}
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
