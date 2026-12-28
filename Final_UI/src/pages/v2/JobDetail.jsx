import { useEffect, useMemo, useState } from "react";
import { Link as Go, useParams } from "react-router-dom";
import { api } from "../../api.js";
import { download, safeUrl, shortDate, useAsync } from "../../lib.js";
import { Async, Hero, Link, Section, Tag } from "../../ui.jsx";
import { BLOCKS, CP_TITLE, STEP_NAME, WAITING, WORKING, getBy, hoursWaiting, label, setBy, siteName, statusText, statusTone, waitText } from "./lib.js";

const STEPS = [["plan", "Plan", "CP1"], ["research", "Research", "CP2"], ["assess", "Assess and review", "CP3"], ["report", "Report", "CP4"]];
const lines = (t) => t.split("\n").map((x) => x.trim()).filter(Boolean);

export default function JobDetail() {
  const { id } = useParams();
  const state = useAsync(() => api.startup(id), [id]);
  const job = state.data;
  const busy = job && WORKING.includes(job.status);
  useEffect(() => { if (!busy) return; const t = setInterval(state.reload, 3000); return () => clearInterval(t); }, [busy, state.reload]);
  return (
    <>
      <Hero kicker="Version 2" title={job?.company || "Startup"}>{job ? statusText(job) : "Loading…"}</Hero>
      <Section aside={<Go className="arrow-link" to="/startups">All startups</Go>}>
        <Async state={state}>{(j) => <Body job={j} reload={state.reload} />}</Async>
      </Section>
    </>
  );
}

function Tracker({ job }) {
  const done = new Set(job.decisions.filter((d) => d.action !== "reject").map((d) => d.checkpoint)); // a reject is not an approval
  return (
    <ol className="v2-steps">
      {STEPS.map(([key, name, cp]) => {
        const on = job.step === key && WORKING.includes(job.status);
        const wait = WAITING[job.status] === cp;
        return <li key={key} className={`${done.has(cp) ? "done" : ""} ${on ? "now" : ""} ${wait ? "wait" : ""}`}><strong>{name}</strong><span>{cp}: {done.has(cp) ? "approved" : wait ? "waiting for you" : on ? "working" : "to come"}</span></li>;
      })}
    </ol>
  );
}

function Body({ job, reload }) {
  const cp = WAITING[job.status];
  return (
    <>
      <Tracker job={job} />
      <p className="muted">{job.website && <>Website: <Link href={safeUrl(job.website)}>{job.website}</Link> · </>}{job.focus ? `Focus: ${job.focus}` : "No focus given"}</p>
      {WAITING[job.status] && <p className="muted" style={{ marginBottom: 16 }}>{waitText(hoursWaiting(job))}{hoursWaiting(job) >= 12 ? " · a reminder is due. Nothing is approved by waiting." : ""}</p>}
      {job.notices?.length > 0 && <div className="banner info"><strong>Please note:</strong><ul>{job.notices.map((n, i) => <li key={i}>{n}</li>)}</ul></div>}
      {WORKING.includes(job.status) && <div className="banner info">{STEP_NAME[job.step] || "Starting"}… This page updates by itself.</div>}
      {job.status === "FAILED" && <Failed job={job} reload={reload} />}
      {cp === "CP1" && <Cp1 job={job} reload={reload} />}
      {cp === "CP2" && <Cp2 job={job} reload={reload} />}
      {cp === "CP3" && <Cp3 job={job} reload={reload} />}
      {cp === "CP4" && <Cp4 job={job} reload={reload} />}
      {job.status === "DONE" && <Final job={job} />}
      {job.decisions.length > 0 && <History job={job} />}
    </>
  );
}

function Failed({ job, reload }) {
  const [msg, setMsg] = useState(null);
  const retry = async () => { try { await api.retryStartup(job.job_id); reload(); } catch (e) { setMsg(e.message); } };
  return (
    <div className="banner error">
      <p><strong>This step stopped:</strong> {job.error}</p>
      {msg && <p>{msg}</p>}
      <button className="btn btn-outline" onClick={retry}>Try again</button>
    </div>
  );
}

/** Approve, edit and approve, or reject with feedback. `edits()` returns what the person changed, or null. */
function Decision({ job, cp, edits, reload, extra }) {
  const [by, setByState] = useState(getBy());
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const send = async (action) => {
    setBusy(true); setMsg(null); setBy(by);
    try {
      const body = { checkpoint: cp, action, by: by.trim() || "reviewer" };
      if (action === "reject") { body.feedback = feedback; if (extra) body.edits = extra(); }
      if (action === "edit") body.edits = edits();
      await api.decide(job.job_id, body); setFeedback(""); reload();
    } catch (e) { setMsg(e.message); } finally { setBusy(false); }
  };
  const changed = edits ? edits() : null;
  return (
    <div className="form-card v2-decision">
      <h3>{CP_TITLE[cp]} ({cp})</h3>
      {msg && <div className="banner error">{msg}</div>}
      <label className="field"><span>Your name</span><input className="input" value={by} onChange={(e) => setByState(e.target.value)} placeholder="Saved with your decision" /></label>
      <div className="v2-buttons">
        <button className="btn" disabled={busy} onClick={() => send("approve")}>Approve</button>
        {edits && <button className="btn btn-outline" disabled={busy || !changed} onClick={() => send("edit")} title={changed ? "" : "Change something first"}>Save my changes and approve</button>}
      </div>
      <label className="field"><span>Or send it back with feedback</span><textarea className="input" rows={3} value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="What should change? Only this step runs again." /></label>
      <div><button className="btn btn-outline" disabled={busy || !feedback.trim()} onClick={() => send("reject")}>Reject with feedback</button></div>
    </div>
  );
}

function Cp1({ job, reload }) {
  const [queries, setQueries] = useState((job.plan?.queries || []).join("\n"));
  const [channels, setChannels] = useState((job.plan?.channels || []).join("\n"));
  const edits = () => {
    const q = lines(queries), c = lines(channels);
    const same = JSON.stringify(q) === JSON.stringify(job.plan.queries) && JSON.stringify(c) === JSON.stringify(job.plan.channels);
    return same ? null : { queries: q, channels: c };
  };
  return (
    <>
      <p className="help">This is what the scout plans to look for. Change the searches or the channels if you want, then approve.</p>
      <div className="form-card">
        <label className="field"><span>Searches (one per line)</span><textarea className="input" rows={5} value={queries} onChange={(e) => setQueries(e.target.value)} /></label>
        <label className="field"><span>Channels (one per line)</span><textarea className="input" rows={4} value={channels} onChange={(e) => setChannels(e.target.value)} /><small className="muted">company_website, gdelt, sec_edgar, trade_rss_feeds, web_search. Remove a line to leave that channel out.</small></label>
        <details><summary>{job.plan.field_ids.length} facts will be looked for</summary><p className="muted">{job.plan.field_ids.map(label).join(", ")}</p></details>
      </div>
      <Decision job={job} cp="CP1" edits={edits} reload={reload} />
    </>
  );
}

function Cp2({ job, reload }) {
  const [dropDocs, setDropDocs] = useState([]);
  const [dropPts, setDropPts] = useState([]);
  const toggle = (list, set, v) => set(list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);
  const key = (p) => `${p.field_id}|${p.source_url}`;
  const edits = () => (dropDocs.length || dropPts.length) ? {
    remove_documents: dropDocs,
    remove_data_points: job.data_points.filter((p) => dropPts.includes(key(p))).map((p) => ({ field_id: p.field_id, source_url: p.source_url })),
  } : null;
  return (
    <>
      <p className="help">Pages and facts the scout found. Tick the ones to remove, then approve. Only public pages the scout is allowed to use are listed.</p>
      <h3>Pages found ({job.documents.length})</h3>
      <div className="list">
        {job.documents.map((d) => (
          <article key={d.doc_id} className="row"><div className="row-main">
            <div className="meta"><strong>{d.title || d.url}</strong><Tag>{d.channel.replaceAll("_", " ")}</Tag><span className="muted">{shortDate(d.published_at)}</span></div>
            <Link href={safeUrl(d.url)}>{d.url}</Link>
            <p className="muted">{job.data_points.filter((p) => p.source_url === d.url).length || "No"} fact(s) found on this page</p></div>
            <label className="field"><input type="checkbox" checked={dropDocs.includes(d.doc_id)} onChange={() => toggle(dropDocs, setDropDocs, d.doc_id)} /> Remove</label></article>
        ))}
        {job.documents.length === 0 && <p className="muted">Nothing was found.</p>}
      </div>
      <h3 style={{ marginTop: 28 }}>Facts found ({job.data_points.length})</h3>
      <div className="list">
        {job.data_points.map((p) => (
          <article key={key(p)} className="row"><div className="row-main">
            <div className="meta"><strong>{label(p.field_id)}:</strong> {p.value}</div>
            <Link href={safeUrl(p.source_url)}>{p.source_url}</Link></div>
            <label className="field"><input type="checkbox" checked={dropPts.includes(key(p))} onChange={() => toggle(dropPts, setDropPts, key(p))} /> Remove</label></article>
        ))}
      </div>
      <Decision job={job} cp="CP2" edits={edits} reload={reload} />
    </>
  );
}

function Cp3({ job, reload }) {
  const [marks, setMarks] = useState({});
  const key = (p) => `${p.field_id}|${p.source_url}`;
  const set = (p, v) => setMarks({ ...marks, [key(p)]: marks[key(p)] === v ? undefined : v });
  const edits = () => {
    const list = job.data_points.filter((p) => marks[key(p)]).map((p) => ({ field_id: p.field_id, source_url: p.source_url, citation: marks[key(p)] }));
    return list.length ? { citations: list } : null;
  };
  const a = job.assessment;
  return (
    <>
      <p className="help">Check each fact against its source. <strong>Confirm</strong> trusts that website next time. <strong>Reject</strong> blocks the website and removes its facts.</p>
      {a && <div className="banner info">Technology readiness (TRL): <strong>{a.trl ?? "not rated yet"}</strong>{a.trl_reason ? ` · ${a.trl_reason}` : ""}{a.is_draft ? " · draft" : ""}</div>}
      <div className="list">
        {[...job.data_points].sort((x, y) => Number(y.conflict) - Number(x.conflict)).map((p) => (
          <article key={key(p)} className="row"><div className="row-main">
            <div className="meta"><strong>{label(p.field_id)}:</strong> {p.value}</div>
            <div className="meta"><Tag tone={p.confidence === "high" ? "green" : ""}>confidence: {p.confidence}</Tag><Tag>site: {p.domain_status}</Tag>{p.conflict && <Tag tone="red">conflict</Tag>}<Tag>{p.citation}</Tag><span className="muted">{shortDate(p.source_date)}</span></div>
            {p.quote && <p className="muted">“{p.quote}”</p>}
            <Link href={safeUrl(p.source_url)}>{p.source_url}</Link></div>
            <div className="v2-buttons">
              <button className={`btn ${marks[key(p)] === "confirmed" ? "" : "btn-outline"}`} title={`Trust ${siteName(p.source_url)} next time`} onClick={() => set(p, "confirmed")}>Confirm</button>
              <button className={`btn ${marks[key(p)] === "rejected" ? "" : "btn-outline"}`} title={`Blocks every page on ${siteName(p.source_url)} for all future jobs`} onClick={() => set(p, "rejected")}>Reject</button>
              {marks[key(p)] === "rejected" && <small className="muted">Blocks every page on {siteName(p.source_url)} for all future jobs.</small>}
            </div></article>
        ))}
        {job.data_points.length === 0 && <p className="muted">No facts are left to check.</p>}
      </div>
      <Decision job={job} cp="CP3" edits={edits} reload={reload} />
    </>
  );
}

function Preview({ job, values, onChange }) {
  return (
    <div className="v2-report">
      {BLOCKS.map(([name, fields]) => (
        <section key={name} className="card"><h3>{name}</h3>
          {fields.map((f) => (
            <label key={f} className="field v2-field"><span>{label(f)}</span>
              {onChange ? <input className={`input ${values[f] === "to complete" ? "v2-empty" : ""}`} value={values[f] ?? ""} onChange={(e) => onChange(f, e.target.value)} /> : <em className={values[f] === "to complete" ? "v2-empty" : ""}>{values[f]}</em>}
            </label>
          ))}
        </section>
      ))}
    </div>
  );
}

function Downloads({ job }) {
  const [msg, setMsg] = useState(null);
  const get = async (fmt) => {
    setMsg(null);
    try { download(await api.startupFile(job.job_id, fmt), `${job.company}.${fmt}`); }
    catch (e) { setMsg(e.message); }
  };
  return (
    <div>
      {msg && <div className="banner info">{msg}</div>}
      <div className="v2-buttons">{["pptx", "pdf", "docx"].map((f) => <button key={f} className="btn btn-outline" onClick={() => get(f)}>Download {f.toUpperCase()}</button>)}</div>
    </div>
  );
}

function Cp4({ job, reload }) {
  const [values, setValues] = useState(job.report?.values || {});
  const [rerun, setRerun] = useState([]);
  const edits = () => {
    const diff = Object.fromEntries(Object.entries(values).filter(([k, v]) => v !== job.report.values[k]));
    return Object.keys(diff).length ? { values: diff } : null;
  };
  const extra = () => (rerun.length ? { rerun } : undefined);
  const a = job.assessment;
  return (
    <>
      <p className="help">The report as it will be sent. Fields without a source say “to complete”. Edit any text, then give the final approval.</p>
      {a && <div className="banner info">Technology readiness (TRL): <strong>{a.trl ?? "not rated yet"}</strong>{a.trl_reason ? ` · ${a.trl_reason}` : ""}</div>}
      <Preview job={job} values={values} onChange={(f, v) => setValues({ ...values, [f]: v })} />
      <Downloads job={job} />
      <div className="form-card"><span><strong>If you reject, run again only:</strong></span>
        <div className="v2-buttons">{STEPS.map(([k, n]) => <label key={k} className="field"><input type="checkbox" checked={rerun.includes(k)} onChange={() => setRerun(rerun.includes(k) ? rerun.filter((x) => x !== k) : [...rerun, k])} /> {n}</label>)}</div>
        <small className="muted">Nothing ticked means only the report is built again.</small></div>
      <Decision job={job} cp="CP4" edits={edits} reload={reload} extra={extra} />
    </>
  );
}

function Final({ job }) {
  return (
    <>
      <div className="banner ok">Approved. The report is final.</div>
      <Preview job={job} values={job.report?.values || {}} />
      <Downloads job={job} />
    </>
  );
}

function History({ job }) {
  return (
    <details style={{ marginTop: 28 }}><summary>Decisions so far ({job.decisions.length})</summary>
      <ul>{job.decisions.map((d, i) => <li key={i}>{d.checkpoint}: {d.action}{d.by ? ` by ${d.by}` : ""}{d.feedback ? ` (“${d.feedback}”)` : ""}</li>)}</ul></details>
  );
}
