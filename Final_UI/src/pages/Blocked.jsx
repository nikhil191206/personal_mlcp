import { useMemo, useState } from "react";
import { useScout } from "../App.jsx";
import { api } from "../api.js";
import { safeUrl, shortDate, useAsync } from "../lib.js";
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
function BlockedSites() {
  const sources = useAsync(() => api.sources(), []);
  const [only, setOnly] = useState("all");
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
                <button className={`chip ${only === "all" ? "on" : ""}`} aria-pressed={only === "all"} onClick={() => setOnly("all")}>All ({rows.length})</button>
                <button className={`chip ${only === "canada" ? "on" : ""}`} aria-pressed={only === "canada"} onClick={() => setOnly("canada")}>Canada ({canada.length})</button>
              </div>
              <div className="cards blocked-grid">
                {shown.map((r) => (
                  <article key={r.id} className="card">
                    <div className="meta"><span className="who"><CompanyMark company={{ company_id: slug(r.name), name: r.name }} name={r.name} /><strong>{r.name}</strong></span></div>
                    <p className="small"><Link href={safeUrl(r.url)}>{r.url}</Link></p>
                    <div className="card-foot"><Tag>not opened</Tag>{isCanada(r) && <Tag>Canada</Tag>}</div>
                    <p className="small muted">Why: {plainReason(r.detail)}.</p>
                  </article>
                ))}
              </div>
              {shown.length === 0 && <p className="muted">No blocked websites in this list.</p>}
            </>
          );
        }}
      </Async>
    </Section>
  );
}

function Story({ story, facts, busy, onReview }) {
  const [tone, grade] = GRADES[story.grade] || ["", story.grade || "Coverage"];
  const review = story.review?.status || "waiting";
  const read = (story.gathered_from || []).filter((g) => g.read);
  const notRead = (story.gathered_from || []).filter((g) => !g.read);
  const sentences = (story.item_ids || []).flatMap((id) => (facts?.[id]?.key_facts || []).slice(0, 2).map((t) => [id, t]));
  return (
    <article className="row">
      <div className="row-main">
        <div className="meta">
          <Tag tone={tone}>{grade}</Tag>
          {review === "waiting" ? <Tag>Waiting for review</Tag> : <Tag tone={review === "correct" ? "green" : ""}>Marked {review}{story.review?.by ? ` by ${story.review.by}` : ""}</Tag>}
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
  const { runId } = useScout();
  const state = useAsync(() => api.blocked(runId), [runId]);
  const [name, setName] = useState(() => localStorage.getItem("scout-name") || "");
  const [showWrong, setShowWrong] = useState(false);
  const [busy, setBusy] = useState(null);
  const [msg, setMsg] = useState(null);

  const counts = useMemo(() => {
    const stories = (state.data?.companies || []).flatMap((c) => c.stories || []);
    const n = (s) => stories.filter((x) => (x.review?.status || "waiting") === s).length;
    return { stories: stories.length, correct: n("correct"), wrong: n("wrong"), waiting: n("waiting") };
  }, [state.data]);

  const mark = async (storyId, status) => {
    if (!name.trim()) { setMsg({ error: "Enter your name first, so the team knows who reviewed this." }); return; }
    localStorage.setItem("scout-name", name.trim());
    setBusy(storyId); setMsg(null);
    try {
      await api.reviewBlocked(storyId, status, name.trim());
      setMsg({ ok: `Saved: marked ${status}.` }); state.reload(); }
    catch (e) { setMsg({ error: e.message }); }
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
        {msg?.ok && <div className="banner ok">{msg.ok}</div>}
        {msg?.error && <div className="banner error">{msg.error}</div>}
        <Async state={state}>
          {(data) => {
            const companies = data?.companies || [];
            if (!companies.length) return <p className="muted">No blocked-website coverage is saved for this run yet.</p>;
            return (
              <>
                <p className="help">{counts.stories} {counts.stories === 1 ? "story" : "stories"} gathered: {counts.correct} correct, {counts.wrong} wrong, {counts.waiting} waiting for review.</p>
                <div className="chips">
                  <label className="field small">Your name{" "}
                    <input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder="For example Ragini" />
                  </label>
                  <button type="button" className={`chip ${showWrong ? "on" : ""}`} aria-pressed={showWrong} onClick={() => setShowWrong((v) => !v)}>
                    {showWrong ? "Hide" : "Show"} wrong stories ({counts.wrong})
                  </button>
                </div>
                {companies.map((c) => {
                  const all = c.stories || [];
                  const shown = showWrong ? all : all.filter((s) => s.review?.status !== "wrong");
                  return (
                    <div key={c.company_id} className="blocked-company">
                      <h3>{c.company}</h3>
                      <p className="small"><strong>{c.company}'s website blocked us:</strong> <span className="mono">{c.original_url || c.blocked_source_id}</span> <Tag>not opened</Tag></p>
                      <p className="small muted">Searched {shortDate(c.searched_at)}. Search credits used: {c.credits_used ?? 0}.</p>
                      {c.notes?.length > 0 && <p className="small">{c.notes.join(" ")}</p>}
                      {all.length === 0 && <p className="muted">No coverage found for this company. The search returned nothing we may read.</p>}
                      {all.length > 0 && shown.length === 0 && <p className="muted">All stories are marked wrong and hidden.</p>}
                      <div className="list">
                        {shown.map((s) => <Story key={s.story_id} story={s} facts={data.facts_by_item} busy={busy} onReview={mark} />)}
                      </div>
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
