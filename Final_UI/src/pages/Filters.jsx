import { useEffect, useState } from "react";
import { useScout } from "../App.jsx";
import { api } from "../api.js";
import { nice, runLabel, useAsync } from "../lib.js";
import { Async, Hero, Section } from "../ui.jsx";
import { Feed } from "./News.jsx";

// What the scout looks for: regions, how recent, technologies, types of news and words. Saving starts a new update
// of the results (about 20 minutes). This is the customisable search of the earlier version of the site.
const REGIONS = { US: "United States", CA: "Canada", MX: "Mexico" };
const lines = (text) => text.split("\n").map((w) => w.trim()).filter(Boolean);

function Chips({ options, value, onChange, format = nice }) {
  const toggle = (o) => onChange(value.includes(o) ? value.filter((v) => v !== o) : [...value, o]);
  return (
    <div className="chips">
      {options.map((o) => (
        <button type="button" key={o} className={`chip ${value.includes(o) ? "on" : ""}`} aria-pressed={value.includes(o)} onClick={() => toggle(o)}>{format(o)}</button>
      ))}
    </div>
  );
}

export default function Filters() {
  const state = useAsync(() => api.settings(), []);
  return (
    <>
      <Hero kicker="What the scout looks for" title="Filters">
        Choose the regions, the topics and how recent the news must be. Press Save and update, and the results are rebuilt with your choices.
      </Hero>
      <Section>
        <Async state={state}>{(data) => <Form data={data} onSaved={state.reload} />}</Async>
      </Section>
      <Results />
    </>
  );
}

function Form({ data, onSaved }) {
  const { pollRerun } = useScout();
  const { settings, options } = data;
  const [f, setF] = useState(null);
  const [status, setStatus] = useState(null);

  useEffect(() => {
    setF({
      regions: settings.regions, recent_months: settings.recent_months,
      technologies: settings.technologies.filter((t) => options.technologies.includes(t)),
      event_types: settings.event_types,
      include: settings.extra_compressor_keywords.join("\n"), exclude: settings.excluded_keywords.join("\n"),
    });
  }, [settings, options]);
  if (!f) return null;
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v }));

  const submit = async (e) => {
    e.preventDefault();
    if (!f.regions.length) { setStatus({ error: "Choose at least one region." }); return; }
    setStatus({ saving: true });
    try {
      const r = await api.saveSettings({
        regions: f.regions, recent_months: Number(f.recent_months), technologies: f.technologies,
        event_types: f.event_types, extra_compressor_keywords: lines(f.include), excluded_keywords: lines(f.exclude),
      });
      setStatus({ ok: r.queued ? "Saved. An update is already running, and a new one starts right after it." : "Saved. The results are updating and will be ready in about 20 minutes." });
      onSaved(); pollRerun();
    } catch (err) { setStatus({ error: err.message }); }
  };

  return (
    <form className="card form-card" onSubmit={submit}>
      <div className="form-section field">
        <span>Regions</span>
        <Chips options={options.regions} value={f.regions} onChange={set("regions")} format={(r) => REGIONS[r] || r} />
        <small className="muted">Only news about these regions is kept.</small>
      </div>
      <div className="form-section field">
        <span>How recent: the last {f.recent_months} month{Number(f.recent_months) === 1 ? "" : "s"}</span>
        <input type="range" min="1" max="60" value={f.recent_months} onChange={(e) => set("recent_months")(e.target.value)} aria-label="How recent, in months" />
        <small className="muted">Older news is left out.</small>
      </div>
      <div className="form-section field">
        <span>Technologies</span>
        <Chips options={options.technologies} value={f.technologies} onChange={set("technologies")} />
        <small className="muted">Choose none to include every technology.</small>
      </div>
      <div className="form-section field">
        <span>Types of news</span>
        <Chips options={options.event_types} value={f.event_types} onChange={set("event_types")} />
        <small className="muted">Choose none to include every type.</small>
      </div>
      <div className="form-section form-grid">
        <label className="field">
          <span>Also count these words as compressor-related</span>
          <textarea className="input" rows="4" value={f.include} onChange={(e) => set("include")(e.target.value)} />
          <small className="muted">One word or phrase per line.</small>
        </label>
        <label className="field">
          <span>Leave out anything containing these words</span>
          <textarea className="input" rows="4" value={f.exclude} onChange={(e) => set("exclude")(e.target.value)} />
          <small className="muted">One word or phrase per line.</small>
        </label>
      </div>
      <div className="form-foot">
        <button className="btn" type="submit" disabled={status?.saving}>{status?.saving ? "Saving…" : "Save and update"}</button>
        <span className="muted">Saving rebuilds the results and takes about 20 minutes.</span>
      </div>
      {status?.ok && <div className="banner ok">{status.ok}</div>}
      {status?.error && <div className="banner error">{status.error}</div>}
    </form>
  );
}

/** The results of the newest update, on this page under the filters. The other pages keep showing the full set of companies. */
function Results() {
  const { runs } = useScout();
  const id = runs.data?.latest;
  const run = useAsync(() => (id ? api.run(id) : Promise.resolve(null)), [id]);
  const companyData = useAsync(() => (id ? api.companies(id) : Promise.resolve(null)), [id]);
  const n = run.data?.items?.length;
  return (
    <Section title="Results of your filters">
      <p className="help">The newest update{id ? `, ${runLabel(id)}` : ""}{n != null ? `: ${n} stories` : ""}. Narrow filters give a short list. Widen them and press Save and update for more. News, Companies and the other pages keep showing the full set.</p>
      <Async state={run}>
        {(env) => (env ? <Feed env={env} companies={companyData.data} /> : <p className="muted">No results yet.</p>)}
      </Async>
    </Section>
  );
}
