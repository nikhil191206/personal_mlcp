import { useMemo, useState } from "react";
import { useScout } from "../App.jsx";
import { api } from "../api.js";
import { byNewest, distinct, haystack, isClientItem, nice, safeUrl, shortDate, useAsync } from "../lib.js";
import { Async, Hero, Link, Section, Tag } from "../ui.jsx";
import CompanyMark from "../CompanyMark.jsx";

const SHOWN = 20;

/** The news feed: search and filters for technology and event type. */
export default function News() {
  const { envelope, runId } = useScout();
  const companyData = useAsync(() => (runId ? api.companies(runId) : Promise.resolve(null)), [runId]);
  return (
    <>
      <Hero kicker="Latest" title="News">
        Short, sourced facts about compressor companies. Every story links to the original page.
      </Hero>
      <Section>
        <Async state={envelope}>
          {(env) => (env ? <Feed env={env} companies={companyData.data} /> : <p className="muted">No results yet.</p>)}
        </Async>
      </Section>
    </>
  );
}

export function Feed({ env, companies }) {
  const items = useMemo(() => env.items.filter((i) => !isClientItem(i) && i.key_facts?.length).sort(byNewest), [env]);
  const [q, setQ] = useState("");
  const [tech, setTech] = useState("");
  const [event, setEvent] = useState("");
  const [more, setMore] = useState(SHOWN);

  const byName = Object.fromEntries((companies?.index.companies || []).map((c) => [c.name.toLowerCase(), c]));
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = items.filter((i) => words.every((w) => haystack(i).includes(w))
    && (!tech || i.technology === tech) && (!event || i.event_type === event));

  return (
    <>
      <div className="filters">
        <input type="search" aria-label="Search" placeholder="Search by company, product or topic…" value={q}
          onChange={(e) => { setQ(e.target.value); setMore(SHOWN); }} />
        <select aria-label="Technology" value={tech} onChange={(e) => { setTech(e.target.value); setMore(SHOWN); }}>
          <option value="">All technologies</option>{distinct(items, "technology").map((t) => <option key={t}>{t}</option>)}
        </select>
        <select aria-label="Event type" value={event} onChange={(e) => { setEvent(e.target.value); setMore(SHOWN); }}>
          <option value="">All event types</option>{distinct(items, "event_type").map((t) => <option key={t} value={t}>{nice(t)}</option>)}
        </select>
      </div>
      <p className="muted count">{shown.length} of {items.length} stories</p>
      <div className="cards">
        {shown.slice(0, more).map((i) => (
          <article key={i.id} className="card">
            <div className="meta">
              <span className="who">{i.company && <CompanyMark company={byName[i.company.toLowerCase()]} name={i.company} />}<strong>{i.company || "Company not stated"}</strong></span>
              <span>{nice(i.event_type) || "other"}</span><span>{shortDate(i.published_at)}</span>
            </div>
            <h3>{i.title}</h3>
            <p>{i.key_facts[0]}</p>
            <div className="card-foot">
              <Tag tone={i.label === "fact" ? "green" : ""}>{i.label === "fact" ? "Independent fact" : "Company statement"}</Tag>
              {i.technology && <Tag>{i.technology}</Tag>}
              <Link href={safeUrl(i.source_url)}>Read the source: {i.source_name}</Link>
            </div>
          </article>
        ))}
      </div>
      {shown.length > more && <button className="btn btn-outline" onClick={() => setMore(more + SHOWN)}>Show more</button>}
      {shown.length === 0 && <p className="muted">Nothing matches. Clear the search or the filters.</p>}
    </>
  );
}
