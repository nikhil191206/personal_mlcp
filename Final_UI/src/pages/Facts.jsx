import { useEffect, useMemo, useState } from "react";
import { useScout } from "../App.jsx";
import { api } from "../api.js";
import { byNewest, isClientItem, nice, safeUrl, shortDate, useAsync } from "../lib.js";
import { Async, Hero, Link, Section } from "../ui.jsx";
import CompanyMark from "../CompanyMark.jsx";
import { slugOf } from "../logos.js";

const REASONS = {
  question: "a question", how_to_advice: "advice to the reader", advertising: "promotional language",
  vague_reference: "vague opening or missing name", cut_off: "incomplete sentence or removed name",
  page_text: "website navigation or boilerplate", off_topic: "off topic", no_detail: "no concrete detail",
  low_score: "model score below the cut-off",
};
const why = (reasons = []) => (reasons.length ? reasons.map((r) => REASONS[r] || nice(r)).join("; ") : REASONS.low_score);

const VIEWS = [["all", "All"], ["", "Not decided"], ["approved", "Important"], ["denied", "Not important"]];

export default function Facts() {
  const { envelope, pollRerun } = useScout();
  const saved = useAsync(() => api.facts(), []);
  const [changes, setChanges] = useState({});
  const [view, setView] = useState("all");
  const [who, setWho] = useState("");
  const [showRejected, setShowRejected] = useState(false);
  const [msg, setMsg] = useState(null);
  useEffect(() => setChanges({}), [saved.data]);

  const save = async () => {
    setMsg(null);
    try {
      const r = await api.saveFacts(changes);
      setMsg({ ok: r.queued ? "Saved. The results will update again right after the current update." : "Saved. The results are updating and will be ready in about 20 minutes." });
      saved.reload(); pollRerun();
    } catch (e) { setMsg({ error: e.message }); }
  };

  return (
    <>
      <Hero kicker="Review" title="Facts">Mark each fact Important or Not important. Not important facts are left out of the next update and the report.</Hero>
      <Section>
        <Async state={saved}>
          {(d) => (
            <Async state={envelope}>
              {(env) => {
                const decisions = { ...d.decisions, ...changes };
                const items = (env?.items || []).filter((i) => !isClientItem(i) && i.key_facts?.length).sort(byNewest);
                const names = [...new Set(items.map((i) => i.company).filter(Boolean))].sort((a, b) => a.localeCompare(b));
                const shown = items.filter((i) => (!who || i.company === who) && (view === "all" || (decisions[i.id] || "") === view)).slice(0, 60);
                const n = Object.keys(changes).length;
                return (
                  <>
                    <p className="help">Click Important or Not important on each fact, then press Save. You can change your mind later.</p>
                    <div className="chips">
                      {VIEWS.map(([k, l]) => <button key={k || "none"} className={`chip ${view === k ? "on" : ""}`} onClick={() => setView(k)}>{l}</button>)}
                      {items.some((i) => i.fact_model) && (
                        <button className={`chip ${showRejected ? "on" : ""}`} aria-pressed={showRejected} onClick={() => setShowRejected((v) => !v)}>
                          {showRejected ? "Hide" : "Show"} sentences the model rejected
                        </button>
                      )}
                      <span className="grow" />
                      <button className="btn" disabled={!n} onClick={save}>{n ? `Save ${n} change${n > 1 ? "s" : ""}` : "No changes"}</button>
                    </div>
                    {names.length > 1 && (
                      <div className="chips" aria-label="Filter by company">
                        <button className={`chip ${who === "" ? "on" : ""}`} onClick={() => setWho("")}>All companies</button>
                        {names.map((n) => (
                          <button key={n} className={`chip ${who === n ? "on" : ""}`} onClick={() => setWho(who === n ? "" : n)}>
                            <CompanyMark company={{ company_id: slugOf(n), name: n }} name={n} /> {n}
                          </button>
                        ))}
                      </div>
                    )}
                    {msg?.ok && <div className="banner ok">{msg.ok}</div>}
                    {msg?.error && <div className="banner error">{msg.error}</div>}
                    <div className="list">
                      {shown.map((i) => {
                        const cur = decisions[i.id] || "";
                        const set = (v) => setChanges((c) => ({ ...c, [i.id]: v }));
                        return (
                          <article key={i.id} className="row">
                            <div className="row-main">
                              <div className="meta"><span className="who">{i.company && <CompanyMark company={{ company_id: slugOf(i.company), name: i.company }} name={i.company} />}<strong>{i.company || "Company not stated"}</strong></span><span>{nice(i.event_type) || "other"}</span><span>{shortDate(i.published_at)}</span></div>
                              <p>{i.key_facts[0]}</p>
                              <Link href={safeUrl(i.source_url)}>{i.source_name}</Link>
                              {i.fact_model && (() => {
                                const mine = (i.fact_candidates || []).find((c) => c.kept && c.text === i.key_facts[0]);
                                const rejected = (i.fact_candidates || []).filter((c) => !c.kept);
                                return (
                                  <>
                                    {mine?.score != null && (
                                      <div className="score"><span>Fact score <strong>{Number(mine.score).toFixed(2)}</strong> (experimental, selected by a scoring model)</span>
                                        <div className="track"><div style={{ width: `${Math.round(mine.score * 100)}%`, background: "var(--green)" }} /></div></div>
                                    )}
                                    {showRejected && rejected.length > 0 && (
                                      <ul className="plain-list muted">{rejected.slice(0, 5).map((c, k) => <li key={k}>{c.text} <em>({c.score != null ? `score ${Number(c.score).toFixed(2)}, ` : ""}{why(c.reasons)})</em></li>)}</ul>
                                    )}
                                  </>
                                );
                              })()}
                            </div>
                            <div className="row-actions" role="group" aria-label="Decision">
                              <button className={`pill ${cur === "approved" ? "on good" : ""}`} onClick={() => set(cur === "approved" ? "" : "approved")}>Important</button>
                              <button className={`pill ${cur === "denied" ? "on bad" : ""}`} onClick={() => set(cur === "denied" ? "" : "denied")}>Not important</button>
                            </div>
                          </article>
                        );
                      })}
                      {shown.length === 0 && <p className="muted">Nothing in this view.</p>}
                    </div>
                  </>
                );
              }}
            </Async>
          )}
        </Async>
      </Section>
    </>
  );
}
