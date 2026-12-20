import { useMemo, useState } from "react";
import { useScout } from "../App.jsx";
import { api } from "../api.js";
import { runLabel, safeUrl, shortDate, useAsync } from "../lib.js";
import { Async, Hero, Link, Section, Tag } from "../ui.jsx";
import CompanyMark from "../CompanyMark.jsx";

// Companies whose own website refuses automated reading. The blocked website is never opened:
// this page only shows what other allowed places say, and lets a person mark each story.

const GRADES = {
  official: ["green", "Official filing"],
  read: ["green", "Read from another website"],
  headline_only: ["", "Headline only"],
};
const WHY_NOT_READ = {
  robots: "robots.txt says no", forbids_automation: "its terms forbid automation", no_terms_page: "no terms page found",
  social_media: "social media", error: "could not be read",
};
const CHOICES = [["correct", "Correct"], ["wrong", "Wrong"], ["unsure", "Unsure"]];


const slug = (t) => (t || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const isCanada = (r) => /\.ca(\/|$)|\.gc\.|canad/i.test(`${r.url} ${r.name}`);
const plainReason = (d = "") => {
  if (/robots\.txt/i.test(d)) return "robots.txt says no";
  if (/terms|automat|robot, spider|bot|crawl|scrap/i.test(d)) return "its terms forbid automated reading";
  if (/needs_permission|permission/i.test(d)) return "needs permission first";
  if (/unreachable|security/i.test(d)) return "could not be reached safely";
  return d.replace(/^refused by the rules:\s*/i, "").slice(0, 110) || "not allowed";
};

/** Every website we are not allowed to read. Never opened. A logo shows only if its file is in src/logos/, never fetched from the site. */
const FIRST_SITES = 6;
const FIRST_STORIES = 3;

function BlockedSites() {
  const sources = useAsync(() => api.sources(), []);
  const [only, setOnly] = useState("all");
  const [all, setAll] = useState(false);   // first a few, then everything on click, so the page is short
  return (
    <Section title="Websites we cannot read">
      <p className="help">These websites do not allow automated reading, so the scout never opens them. Each is listed with the reason.</p>
      <Async state={sources}>
        {(groups) => {
          const rows = groups.blocked || [];
          const canada = rows.filter(isCanada);
          const shown = only === "canada" ? canada : rows;
          return (
            <>
              <div className="chips">
                <button className={`chip ${only === "all" ? "on" : ""}`} aria-pressed={only === "all"} onClick={() => { setOnly("all"); setAll(false); }}>All ({rows.length})</button>
                <button className={`chip ${only === "canada" ? "on" : ""}`} aria-pressed={only === "canada"} onClick={() => { setOnly("canada"); setAll(false); }}>Canada ({canada.length})</button>
              </div>
              <div className="cards blocked-grid">
                {(all ? shown : shown.slice(0, FIRST_SITES)).map((r) => (
                  <article key={r.id} className="card">
                    <div className="meta"><span className="who"><CompanyMark company={{ company_id: slug(r.name), name: r.name }} name={r.name} /><strong>{r.name}</strong></span></div>
                    <p className="small"><Link href={safeUrl(r.url)}>{r.url}</Link></p>
                    <div className="card-foot"><Tag>not opened</Tag>{isCanada(r) && <Tag>Canada</Tag>}</div>
                    <p className="small muted">Why: {plainReason(r.detail)}.</p>
                  </article>
                ))}
              </div>
              {shown.length > FIRST_SITES && (
                <button type="button" className="btn btn-outline more-btn" onClick={() => setAll((v) => !v)}>
                  {all ? "Show fewer websites" : `Show all ${shown.length} websites`}
                </button>
              )}
              {shown.length === 0 && <p className="muted">No blocked websites in this list.</p>}
            </>
          );
        }}
      </Async>
    </Section>
  );
}

function Story({ story, facts, busy, marked, onReview }) {
  const [tone, grade] = GRADES[story.grade] || ["", story.grade || "Coverage"];
  const review = marked || story.review?.status || "waiting";
  const read = (story.gathered_from || []).filter((g) => g.read);
  const notRead = (story.gathered_from || []).filter((g) => !g.read);
  const sentences = (story.item_ids || []).flatMap((id) => (facts?.[id]?.key_facts || []).slice(0, 2).map((t) => [id, t]));
  return (
    <article className="row">
      <div className="row-main">
        <div className="meta">
          <Tag tone={tone}>{grade}</Tag>
          {review === "waiting" ? <Tag>Waiting for review</Tag> : <Tag tone={review === "correct" ? "green" : ""}>Marked {review}{!marked && story.review?.by ? ` by ${story.review.by}` : ""}{busy === story.story_id ? " (saving…)" : ""}</Tag>}
        </div>
        <strong>{story.headline}</strong>
        {safeUrl(story.headline_url) && <Link href={story.headline_url}>Open the headline</Link>}
        {sentences.length > 0 && <ul className="plain-list">{sentences.map(([id, t], i) => <li key={`${id}-${i}`}>{t}</li>)}</ul>}
        {read.length > 0 && <p className="small"><strong>Information gathered from:</strong> {read.map((g, i) => <span key={`${g.url}-${i}`}>{i ? ", " : ""}<Link href={safeUrl(g.url)}>{g.name || g.domain}</Link></span>)}</p>}
        {notRead.length > 0 && <p className="small muted"><strong>Not read:</strong> {notRead.map((g) => `${g.name || g.domain} (${WHY_NOT_READ[g.why_not_read] || g.why_not_read || "not allowed"})`).join("; ")}</p>}
        {story.also_reported_by?.length > 0 && <p className="small muted">Also reported by {story.also_reported_by.join(", ")}.</p>}
      </div>
      <div className="row-actions">
        <div className="seg" role="group" aria-label={`Mark: ${story.headline}`}>
          {CHOICES.map(([value, label]) => (
            <button key={value} type="button" className={review === value ? "on" : ""} aria-pressed={review === value}
              disabled={busy === story.story_id} onClick={() => onReview(story.story_id, value)}>{label}</button>
          ))}
        </div>
      </div>
    </article>
  );
}

export default function Blocked() {
  const { runs } = useScout();
  const [pick, setPick] = useState("");   // "" = the newest update that has blocked-website coverage
  const state = useAsync(() => api.blocked(pick || undefined), [pick]);
  const ids = [...(runs.data?.runs || [])].sort((a, b) => b.localeCompare(a));
  const [showWrong, setShowWrong] = useState(false);
  const [openCo, setOpenCo] = useState({});   // companies whose full story list is open
  const [busy, setBusy] = useState(null);
  const [marks, setMarks] = useState({});   // story id -> status chosen on this page: shown at once, saved in the background
  const [msg, setMsg] = useState(null);

  const counts = useMemo(() => {
    const stories = (state.data?.companies || []).flatMap((c) => c.stories || []);
    const n = (s) => stories.filter((x) => (marks[x.story_id] || x.review?.status || "waiting") === s).length;
    return { stories: stories.length, correct: n("correct"), wrong: n("wrong"), waiting: n("waiting") };
  }, [state.data, marks]);

  const mark = async (storyId, status) => {
    const before = marks[storyId];
    setMarks((m) => ({ ...m, [storyId]: status }));   // the click shows at once
    setBusy(storyId); setMsg(null);
    try {
      await api.reviewBlocked(storyId, status, "Team");
      setMsg({ ok: status === "wrong" ? "Saved. That story is marked Wrong and now hidden. Press “Show wrong stories” to see it again." : `Saved. The story is marked ${status[0].toUpperCase()}${status.slice(1)}.` });
    } catch (e) {
      setMarks((m) => { const n = { ...m }; if (before) n[storyId] = before; else delete n[storyId]; return n; });   // put it back
      setMsg({ error: `Not saved: ${e.message}` });
    }
    setBusy(null);
  };

  return (
    <>
      <Hero kicker="Review" title="Blocked websites">
        Some companies do not let us read their own website. We never open it. Here is what official filings and other
        allowed websites say about them, and you mark each story Correct, Wrong or Unsure.
      </Hero>
      <BlockedSites />
      <Section title="Coverage from other websites">
        {msg?.ok && <div className="banner ok sticky-msg">{msg.ok}</div>}
        {msg?.error && <div className="banner error sticky-msg">{msg.error}</div>}
        <label className="field small coverage-pick"><span>Update</span>
          <select className="input" value={pick} onChange={(e) => setPick(e.target.value)}>
            <option value="">Newest with coverage</option>
            {ids.map((id) => <option key={id} value={id}>{runLabel(id)}</option>)}
          </select>
        </label>
        <Async state={state}>
          {(data) => {
            const companies = data?.companies || [];
            if (!companies.length) return <p className="muted">No blocked-website coverage was made for this update. Pick another update above.</p>;
            return (
              <>
                <p className="help">Update from {runLabel(data.run_id)}. {counts.stories} {counts.stories === 1 ? "story" : "stories"} gathered: {counts.correct} correct, {counts.wrong} wrong, {counts.waiting} waiting for review.</p>
                <div className="chips">
                  {counts.wrong > 0 && (
                    <button type="button" className={`chip ${showWrong ? "on" : ""}`} aria-pressed={showWrong} onClick={() => setShowWrong((v) => !v)}>
                      {showWrong ? "Hide" : "Show"} wrong stories ({counts.wrong})
                    </button>
                  )}
                </div>
                {companies.map((c) => {
                  const all = c.stories || [];
                  const shown = showWrong ? all : all.filter((s) => (marks[s.story_id] || s.review?.status) !== "wrong");
                  return (
                    <div key={c.company_id} className="blocked-company">
                      <h3 className="company-head"><CompanyMark company={{ company_id: c.company_id, name: c.company }} name={c.company} /><span>{c.company}</span></h3>
                      <p className="small"><strong>{c.company}'s website blocked us:</strong> <span className="mono">{c.original_url || c.blocked_source_id}</span> <Tag>not opened</Tag></p>
                      <p className="small muted">Searched {shortDate(c.searched_at)}. Search credits used: {c.credits_used ?? 0}.</p>
                      {c.notes?.length > 0 && <p className="small">{c.notes.join(" ")}</p>}
                      {all.length === 0 && <p className="muted">No coverage found for this company. The search returned nothing we may read.</p>}
                      {all.length > 0 && shown.length === 0 && <p className="muted">All stories are marked wrong and hidden.</p>}
                      <div className="list">
                        {(openCo[c.company_id] ? shown : shown.slice(0, FIRST_STORIES)).map((s) => <Story key={s.story_id} story={s} facts={data.facts_by_item} busy={busy} marked={marks[s.story_id]} onReview={mark} />)}
                      </div>
                      {shown.length > FIRST_STORIES && (
                        <button type="button" className="btn btn-outline more-btn" onClick={() => setOpenCo((o) => ({ ...o, [c.company_id]: !o[c.company_id] }))}>
                          {openCo[c.company_id] ? "Show fewer stories" : `Show all ${shown.length} stories`}
                        </button>
                      )}
                    </div>
                  );
                })}
              </>
            );
          }}
        </Async>
      </Section>
    </>
  );
}
