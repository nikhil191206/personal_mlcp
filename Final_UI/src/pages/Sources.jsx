import { useState } from "react";
import { useScout } from "../App.jsx";
import { api } from "../api.js";
import { nice, safeUrl, useAsync } from "../lib.js";
import { Link as Go } from "react-router-dom";
import { Async, Hero, Link, Section, Tag } from "../ui.jsx";
import CompanyMark from "../CompanyMark.jsx";
import { slugOf } from "../logos.js";

const TABS = [["confirmed", "Confirmed", "Undo", "pending"], ["to_confirm", "To confirm", "Confirm", "confirmed"], ["blocked", "Cannot be used", null, null]];

/** The sources list with its Confirm buttons. Used on the Home page. */
export function SourcesPanel() {
  const { pollRerun } = useScout();
  const state = useAsync(() => api.sources(), []);
  const [tab, setTab] = useState("to_confirm");
  const [msg, setMsg] = useState(null);

  const act = async (row, value) => {
    setMsg(null);
    try { await api.setSource(row.id, value); setMsg({ ok: `Saved: ${row.name}. The results are updating and will be ready in about 20 minutes.` }); state.reload(); pollRerun(); }
    catch (e) { setMsg({ error: e.message }); }
  };

  return (
    <>
      <div>
        <div className="banner info">Confirming records the team's decision. It is not an approval by Atlas Copco.</div>
        {msg?.ok && <div className="banner ok">{msg.ok}</div>}
        {msg?.error && <div className="banner error">{msg.error}</div>}
        <Async state={state}>
          {(groups) => {
            const [, , button, value] = TABS.find(([k]) => k === tab);
            const rows = groups[tab] || [];
            return (
              <>
                <p className="help">{tab === "confirmed" ? "Sources you have confirmed. Facts from them are included." : tab === "to_confirm" ? "Safe to read. Confirm the ones you want facts from." : "These websites do not allow automated reading, so the scout never uses them."}</p>
                <div className="tabs">
                  {TABS.map(([k, l]) => <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l} <span>{(groups[k] || []).length}</span></button>)}
                </div>
                <div className="list">
                  {rows.map((r) => (
                    <article key={r.id} className="row">
                      <div className="row-main">
                        <div className="meta"><span className="who"><CompanyMark company={{ company_id: slugOf(r.name), name: r.name }} name={r.name} /><strong>{r.name}</strong></span><Tag>{nice(r.type)}</Tag><Tag>{r.kind === "registered" ? "registered" : "found by the scout"}</Tag></div>
                        <Link href={safeUrl(r.url)}>{r.url}</Link>
                        {r.detail && <p>{r.detail}</p>}
                        {typeof r.score === "number" && (
                          <div className="score"><span>Trust score <strong>{r.score}</strong>/100</span>
                            <div className="track"><div style={{ width: `${r.score}%`, background: r.score >= 70 ? "var(--green)" : r.score >= 40 ? "var(--sand-dark)" : "var(--red)" }} /></div>
                          </div>
                        )}
                      </div>
                      {button && <div className="row-actions"><button className="btn btn-outline" onClick={() => act(r, value)}>{button}</button></div>}
                    </article>
                  ))}
                  {rows.length === 0 && <p className="muted">Nothing here.</p>}
                </div>
              </>
            );
          }}
        </Async>
      </div>
    </>
  );
}

export default function Sources() {
  return (
    <>
      <Hero kicker="Where facts come from" title="Sources">
        Confirm the sources you are happy with. Blocked sources are listed with the reason, and we never read them.
      </Hero>
      <Section>
        <p className="help">Looking for more websites to read? <Go className="arrow-link" to="/find-sources">Find more sources</Go></p>
        <SourcesPanel />
      </Section>
    </>
  );
}
