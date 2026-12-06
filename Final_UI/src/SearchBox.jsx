import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useScout } from "./App.jsx";
import { api } from "./api.js";
import { distinct, haystack, isClientItem, nice, safeUrl, shortDate, useAsync } from "./lib.js";
import CompanyMark from "./CompanyMark.jsx";

// A small search icon in the header. It opens a full-screen search over everything on this site, with content types and
// filters, like the search on atlascopcogroup.com. Nothing is sent anywhere: it searches data already loaded here.
const TYPES = [["all", "All content"], ["news", "News"], ["companies", "Companies"], ["sources", "Sources"], ["blocked", "Blocked websites"], ["reports", "Reports"]];
const REGIONS = { US: "United States", CA: "Canada", MX: "Mexico" };
const WHEN = [["", "Any time"], ["3", "Last 3 months"], ["6", "Last 6 months"], ["12", "Last 12 months"]];
const LIMIT = 8;
const slug = (t) => (t || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const REPORTS = [
  ["The brief as PowerPoint", "Slides for the meeting: facts, sources and why it matters."],
  ["The brief as PDF", "The same brief as a document to send or print."],
  ["One-page report for each company", "On the Companies page, as PDF or PowerPoint, with the company's logo."],
];

export default function SearchBox() {
  const [params] = useSearchParams();
  const first = params.get("search");   // a link like /?search=sullair opens the search with that word
  const [open, setOpen] = useState(first !== null);
  return (
    <>
      <button type="button" className="search-btn" aria-label="Search" title="Search" onClick={() => setOpen(true)}>
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" strokeWidth="2" /><path d="M15.5 15.5 21 21" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
      </button>
      {open && <Overlay start={first || ""} onClose={() => setOpen(false)} />}
    </>
  );
}

function Overlay({ start, onClose }) {
  const { envelope, runId } = useScout();
  const companies = useAsync(() => (runId ? api.companies(runId) : Promise.resolve(null)), [runId]);
  const sources = useAsync(() => api.sources(), []);
  const [q, setQ] = useState(start);
  const [type, setType] = useState("all");
  const [region, setRegion] = useState("");
  const [tech, setTech] = useState("");
  const [event, setEvent] = useState("");
  const [months, setMonths] = useState("");
  const input = useRef(null);
  const go = useNavigate();

  useEffect(() => {
    input.current?.focus();
    const key = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", key);
    const old = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", key); document.body.style.overflow = old; };
  }, [onClose]);

  const items = useMemo(() => (envelope.data?.items || []).filter((i) => !isClientItem(i) && i.key_facts?.length), [envelope.data]);
  const list = companies.data?.index.companies || [];
  const filtering = Boolean(region || tech || event || months);
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const ready = (words.length > 0 && q.trim().length >= 2) || filtering;

  const found = useMemo(() => {
    if (!ready) return null;
    const all = (text) => words.every((w) => text.toLowerCase().includes(w));
    const cutoff = months ? new Date(Date.now() - Number(months) * 30.44 * 86400000).toISOString().slice(0, 10) : "";
    const news = items.filter((i) => all(haystack(i)) && (!region || i.region === region) && (!tech || i.technology === tech)
      && (!event || i.event_type === event) && (!cutoff || (i.published_at || "") >= cutoff))
      .sort((a, b) => (b.published_at || "").localeCompare(a.published_at || ""));
    const ids = new Set(news.map((i) => i.id));
    const comp = list.filter((c) => all(`${c.name} ${Object.keys(c.technologies || {}).join(" ")} ${Object.keys(c.regions || {}).join(" ")}`)
      && (!region || c.regions?.[region]) && (!tech || c.technologies?.[tech]) && (!event || c.event_types?.[event])
      && (!filtering || c.item_ids.some((id) => ids.has(id))));
    const src = [...(sources.data?.confirmed || []).map((r) => ({ ...r, state: "Confirmed" })), ...(sources.data?.to_confirm || []).map((r) => ({ ...r, state: "To confirm" }))]
      .filter((r) => all(`${r.name} ${r.url} ${r.type}`));
    const blocked = (sources.data?.blocked || []).filter((r) => all(`${r.name} ${r.url}`));
    const reports = REPORTS.filter(([t, d]) => type === "reports" ? all(`${t} ${d}`) || !words.length : words.length && /report|brief|pdf|power|ppt|slide|download/.test(q.toLowerCase()));
    return { news, companies: comp, sources: filtering ? [] : src, blocked: filtering ? [] : blocked, reports: filtering ? [] : reports };
  }, [ready, q, region, tech, event, months, items, list, sources.data, type]);  // eslint-disable-line react-hooks/exhaustive-deps

  const byName = Object.fromEntries(list.map((c) => [c.name.toLowerCase(), c]));
  const show = (k) => type === "all" || type === k;
  const total = found ? Object.values(found).reduce((n, a) => n + a.length, 0) : 0;
  const visit = (to) => { onClose(); go(to); };
  const clear = () => { setRegion(""); setTech(""); setEvent(""); setMonths(""); };

  return (
    <div className="search-overlay" role="dialog" aria-modal="true" aria-label="Search" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="search-panel">
        <div className="search-top">
          <input ref={input} className="search-input" type="search" value={q} onChange={(e) => setQ(e.target.value)}
            placeholder="Search companies, news, sources and reports" aria-label="Search" />
          <button type="button" className="search-close" onClick={onClose} aria-label="Close search">Close ×</button>
        </div>
        <div className="chips">
          {TYPES.map(([k, l]) => (
            <button key={k} type="button" className={`chip ${type === k ? "on" : ""}`} aria-pressed={type === k} onClick={() => setType(k)}>
              {l}{found && k !== "all" ? ` (${found[k].length})` : ""}
            </button>
          ))}
        </div>
        <div className="search-filters">
          <span>Filters</span>
          <select aria-label="Region" value={region} onChange={(e) => setRegion(e.target.value)}>
            <option value="">All regions</option>{Object.entries(REGIONS).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </select>
          <select aria-label="Technology" value={tech} onChange={(e) => setTech(e.target.value)}>
            <option value="">All technologies</option>{distinct(items, "technology").map((t) => <option key={t}>{t}</option>)}
          </select>
          <select aria-label="Type of news" value={event} onChange={(e) => setEvent(e.target.value)}>
            <option value="">All types of news</option>{distinct(items, "event_type").map((t) => <option key={t} value={t}>{nice(t)}</option>)}
          </select>
          <select aria-label="How recent" value={months} onChange={(e) => setMonths(e.target.value)}>
            {WHEN.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          {filtering && <button type="button" className="search-clear" onClick={clear}>Clear filters</button>}
        </div>
        <div className="search-results">
          {!found && <p className="muted">Type at least two letters, for example a company such as Sullair, a topic such as oil-free, or “report”. You can also use only the filters.</p>}
          {found && total === 0 && <p className="muted">Nothing found. Try a shorter word or clear the filters.</p>}

          {found && show("companies") && found.companies.length > 0 && (
            <section><h3>Companies</h3>
              {found.companies.slice(0, LIMIT).map((c) => (
                <button key={c.company_id} type="button" className="hit" onClick={() => visit(`/companies?open=${encodeURIComponent(c.company_id)}`)}>
                  <CompanyMark company={c} name={c.name} /><strong>{c.name}</strong>
                  <span className="muted">{c.item_ids.length} {c.item_ids.length === 1 ? "fact" : "facts"}</span>
                </button>
              ))}
            </section>
          )}

          {found && show("news") && found.news.length > 0 && (
            <section><h3>News</h3>
              {found.news.slice(0, LIMIT).map((i) => {
                const href = safeUrl(i.source_url);
                const body = (
                  <>
                    <CompanyMark company={byName[(i.company || "").toLowerCase()]} name={i.company || "?"} />
                    <span><strong>{i.title}</strong><br /><span className="muted">{i.company || "Company not stated"} · {nice(i.event_type) || "other"} · {shortDate(i.published_at)}</span></span>
                  </>
                );
                return href ? <a key={i.id} className="hit" href={href} target="_blank" rel="noopener noreferrer">{body}</a> : <div key={i.id} className="hit">{body}</div>;
              })}
              {found.news.length > LIMIT && <p className="muted small">Showing {LIMIT} of {found.news.length}. The News page has the full list.</p>}
            </section>
          )}

          {found && show("sources") && found.sources.length > 0 && (
            <section><h3>Sources</h3>
              {found.sources.slice(0, LIMIT).map((r) => (
                <button key={r.id} type="button" className="hit" onClick={() => visit("/sources")}>
                  <CompanyMark company={{ company_id: slug(r.name), name: r.name }} name={r.name} />
                  <span><strong>{r.name}</strong><br /><span className="muted">{r.url} · {r.state}</span></span>
                </button>
              ))}
            </section>
          )}

          {found && show("blocked") && found.blocked.length > 0 && (
            <section><h3>Blocked websites</h3>
              {found.blocked.slice(0, LIMIT).map((r) => (
                <button key={r.id} type="button" className="hit" onClick={() => visit("/blocked")}>
                  <CompanyMark company={{ company_id: slug(r.name), name: r.name }} name={r.name} />
                  <span><strong>{r.name}</strong><br /><span className="muted">{r.url} · not opened</span></span>
                </button>
              ))}
            </section>
          )}

          {found && show("reports") && found.reports.length > 0 && (
            <section><h3>Reports</h3>
              {found.reports.map(([t, d]) => (
                <button key={t} type="button" className="hit" onClick={() => visit(t.startsWith("One-page") ? "/companies" : "/report")}>
                  <span><strong>{t}</strong><br /><span className="muted">{d}</span></span>
                </button>
              ))}
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
