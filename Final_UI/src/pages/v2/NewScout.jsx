import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../api.js";
import { Hero, Section } from "../../ui.jsx";

// Enter one startup (name, optional website and focus) or paste a list of many. A job starts at once.
export default function NewScout() {
  const nav = useNavigate();
  const [f, setF] = useState({ company: "", website: "", focus: "", list: "" });
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const one = async (e) => {
    e.preventDefault(); setBusy(true); setMsg(null);
    try { const job = await api.newStartup({ company: f.company, website: f.website, focus: f.focus }); nav(`/startups/${job.job_id}`); }
    catch (err) { setMsg({ error: err.message }); setBusy(false); }
  };
  const many = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await api.newStartups({ text: f.list, focus: f.focus });
      const skipped = r.skipped.length ? ` ${r.skipped.length} skipped (${r.skipped.map((s) => `${s.name}: ${s.reason}`).join("; ")}).` : "";
      setMsg({ ok: `${r.created.length} startup(s) started.${skipped}` });
      if (r.created.length) setTimeout(() => nav("/startups"), skipped ? 3500 : 800); else setBusy(false);
    } catch (err) { setMsg({ error: err.message }); setBusy(false); }
  };

  return (
    <>
      <Hero kicker="Version 2" title="Scout a startup">Type a startup's name. The scout plans the research, collects what it finds and builds a report, and you approve it at four points.</Hero>
      <Section>
        {msg?.ok && <div className="banner ok">{msg.ok}</div>}
        {msg?.error && <div className="banner error">{msg.error}</div>}
        <form className="form-card" onSubmit={one}>
          <label className="field"><span>Startup name</span><input className="input" value={f.company} onChange={set("company")} placeholder="For example: ABC Compressors" required /></label>
          <label className="field"><span>Website (optional)</span><input className="input" value={f.website} onChange={set("website")} placeholder="example.com" /><small className="muted">Helps the scout find the right company.</small></label>
          <label className="field"><span>Focus (optional)</span><input className="input" value={f.focus} onChange={set("focus")} placeholder="For example: heat recovery, patents" /><small className="muted">What the research should look at most.</small></label>
          <button className="btn" disabled={busy || !f.company.trim()}>{busy ? "Starting…" : "Start scouting"}</button>
        </form>
        <h2 style={{ margin: "36px 0 12px" }}>Or many startups at once</h2>
        <div className="form-card">
          <label className="field"><span>One name per line (or a CSV with the name in the first column)</span>
            <textarea className="input" rows={6} value={f.list} onChange={set("list")} placeholder={"Alpha Pumps\nBeta Vacuum\nGamma Air"} /></label>
          <small className="muted">Repeated names and startups that already have a job are skipped. The focus above is used for all of them.</small>
          <div><button type="button" className="btn btn-outline" disabled={busy || !f.list.trim()} onClick={many}>Start all</button></div>
        </div>
      </Section>
    </>
  );
}
