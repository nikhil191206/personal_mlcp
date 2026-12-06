import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useScout } from "../App.jsx";
import { api } from "../api.js";
import { download, nice, safeUrl, shortDate, useAsync } from "../lib.js";
import { logoSrc } from "../logos.js";
import { Async, Hero, Link, Section, Tag } from "../ui.jsx";

/** The company's logo: the bundled file in src/logos/<company-id>.*, else the logo read from its website,
 *  else the first letter of the name. */
function Logo({ company }) {
  const name = company.name;
  const isClient = name.toLowerCase().startsWith("atlas copco");
  const src = isClient ? "/atlas-copco-group-logo.png" : logoSrc(company);
  const [failed, setFailed] = useState(false);
  if (!src || failed) return <div className="logo-box initial" aria-hidden>{name.slice(0, 1)}</div>;
  const onDark = isClient || /white|light|inverse/i.test(src);   // a white logo needs a dark box
  return (
    <div className={`logo-box ${onDark ? "dark" : ""}`}>
      <img src={src} alt={`${name} logo`} decoding="async" referrerPolicy="no-referrer" onError={() => setFailed(true)} />
    </div>
  );
}

const top = (counts) => Object.entries(counts || {}).sort((a, b) => b[1] - a[1]).map(([k]) => k);
const KIND = { email: "Email", phone: "Phone", address: "Address", website: "Website" };

/** The company's summary, public contact details and images. Says plainly when the website was not read. */
function Profile({ c }) {
  const topics = top(c.event_types).map(nice).slice(0, 2).join(" and ");
  const tech = top(c.technologies).slice(0, 2).join(", ");
  const region = top(c.regions).slice(0, 3).join(", ");
  const pics = (c.images || []).filter((p) => safeUrl(p.url)).slice(0, 4);
  const read = c.contacts.length > 0 || c.logo || pics.length > 0;
  return (
    <div className="profile">
      <p>
        <strong>Summary:</strong> {c.name} appears in {c.item_ids.length} {c.item_ids.length === 1 ? "fact" : "facts"}
        {c.last_published ? `, the latest from ${shortDate(c.last_published)}` : ""}.
        {topics && ` Main topic: ${topics}.`}{tech && ` Technology: ${tech}.`}{region && ` Region: ${region}.`}
      </p>
      {c.website && <p><strong>Website:</strong> <Link href={safeUrl(c.website)}>{c.website}</Link></p>}
      {c.contacts.length > 0 && (
        <div>
          <strong>Public contact details</strong>
          <ul className="plain-list">
            {c.contacts.map((k, i) => <li key={i}>{KIND[k.kind] || k.kind}: {k.kind === "website" ? <Link href={safeUrl(k.value)}>{k.value}</Link> : k.value}</li>)}
          </ul>
          <p className="small muted">Company contact details only, never a person's.</p>
        </div>
      )}
      {pics.length > 0 && (
        <div className="pics">{pics.map((p, i) => <img key={i} src={p.url} alt={p.alt || `${c.name} image`} loading="lazy" referrerPolicy="no-referrer" onError={(e) => { e.currentTarget.style.display = "none"; }} />)}</div>
      )}
      {!read && <p className="muted">{c.profile_status === "not read yet" ? "This company's website has not been read yet, so there are no contact details or images." : `Contact details and images: ${c.profile_status}.`}</p>}
    </div>
  );
}

export default function Companies() {
  const { runId } = useScout();
  const state = useAsync(() => (runId ? api.companies(runId) : Promise.resolve(null)), [runId]);
  return (
    <>
      <Hero kicker="Company view" title="Companies">Every fact grouped by company, with its logo, public contact details and images, marked Confirmed or Not confirmed with the reason. Download a one-page report for each company as PDF or PowerPoint.</Hero>
      <Section>
        <Async state={state}>{(d) => (d ? <List d={d} runId={runId} /> : <p className="muted">No data yet.</p>)}</Async>
      </Section>
    </>
  );
}

function List({ d, runId }) {
  const [params] = useSearchParams();
  const [open, setOpen] = useState(params.get("open"));
  useEffect(() => {
    if (open) document.getElementById(`company-${open}`)?.scrollIntoView({ block: "center" });
  }, []);  // eslint-disable-line react-hooks/exhaustive-deps
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const companies = useMemo(() => [...d.index.companies].sort((a, b) => b.item_ids.length - a.item_ids.length), [d]);

  const get = async (c, fmt) => {
    setBusy(`${c.company_id}${fmt}`); setError(null);
    try { download(await api.companyReport(runId, c.company_id, fmt), `${c.company_id}_${runId}.${fmt}`); }
    catch (e) { setError(e.message); }
    setBusy(null);
  };

  return (
    <>
      {error && <div className="banner error">{error}</div>}
      <div className="list">
        {companies.map((c) => {
          const items = c.item_ids.map((id) => d.items[id]).filter(Boolean);
          const isOpen = open === c.company_id;
          return (
            <article key={c.company_id} id={`company-${c.company_id}`} className="row column">
              <div className="row-top">
                <Logo company={c} />
                <div className="row-main">
                  <div className="meta"><strong>{c.name}</strong><span>{c.item_ids.length} {c.item_ids.length === 1 ? "fact" : "facts"}</span><span>{c.confirmed_item_ids.length} confirmed</span>
                    {c.last_published && <span>latest {shortDate(c.last_published)}</span>}</div>
                  <p>{Object.keys(c.technologies).join(", ") || "Technology not stated"}</p>
                </div>
                <div className="row-actions">
                  <button className="btn btn-outline" onClick={() => setOpen(isOpen ? null : c.company_id)}>{isOpen ? "Hide details" : "Show details"}</button>
                  <button className="btn btn-outline" disabled={!!busy} onClick={() => get(c, "pdf")}>{busy === `${c.company_id}pdf` ? "Building…" : "PDF"}</button>
                  <button className="btn btn-outline" disabled={!!busy} onClick={() => get(c, "pptx")}>{busy === `${c.company_id}pptx` ? "Building…" : "PowerPoint"}</button>
                </div>
              </div>
              {isOpen && (
                <div className="sub-list">
                  <Profile c={c} />
                  {items.map((i) => (
                    <div key={i.id} className="sub">
                      <div className="meta"><Tag tone={i.validation?.status === "confirmed" ? "green" : ""}>{i.validation?.status === "confirmed" ? "Confirmed" : "Not confirmed"}</Tag>
                        <span>{nice(i.event_type)}</span><span>{shortDate(i.published_at)}</span></div>
                      <p>{i.key_facts?.[0] || i.title}</p>
                      {i.validation?.reasons?.length > 0 && <p className="muted">Why: {i.validation.reasons.join("; ")}</p>}
                      <Link href={safeUrl(i.source_url)}>{i.source_name}</Link>
                    </div>
                  ))}
                </div>
              )}
            </article>
          );
        })}
        {companies.length === 0 && <p className="muted">No companies were found in this run.</p>}
      </div>
    </>
  );
}
