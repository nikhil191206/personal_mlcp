import { useEffect, useState } from "react";
import { Link as Go } from "react-router-dom";
import { api } from "../../api.js";
import { runLabel, useAsync } from "../../lib.js";
import { Async, Hero, Section, Tag } from "../../ui.jsx";
import { FILTERS, WAITING, WORKING, hoursWaiting, matchFilter, statusText, statusTone, waitText } from "./lib.js";
import CompanyMark from "../../CompanyMark.jsx";
import { slugOf } from "../../logos.js";

export default function Jobs() {
  const state = useAsync(() => api.startups(), []);
  const [filter, setFilter] = useState("all");
  const busy = (state.data?.jobs || []).some((j) => WORKING.includes(j.status));
  useEffect(() => { if (!busy) return; const t = setInterval(state.reload, 4000); return () => clearInterval(t); }, [busy, state.reload]);
  return (
    <>
      <Hero kicker="Version 2" title="Startups">Every startup you scouted, and what each one is waiting for.</Hero>
      <Section aside={<Go className="btn" to="/startups/new">Scout a startup</Go>}>
        <Async state={state}>
          {({ jobs, reminders }) => (
            <>
              {reminders.length > 0 && <div className="banner info">{reminders.length} startup(s) have waited for a decision for a long time. Nothing is approved by waiting.</div>}
              {jobs.length === 0 && <p className="muted">No startup yet. Press “Scout a startup” to begin.</p>}
              {jobs.length > 0 && (
                <div className="v2-buttons" role="group" aria-label="Show">
                  {FILTERS.map(([k, name]) => <button key={k} className={`btn ${filter === k ? "" : "btn-outline"}`} onClick={() => setFilter(k)}>{name} ({jobs.filter((j) => matchFilter(j, k)).length})</button>)}
                </div>
              )}
              {jobs.length > 0 && jobs.filter((j) => matchFilter(j, filter)).length === 0 && <p className="muted">Nothing here.</p>}
              <div className="list">
                {jobs.filter((j) => matchFilter(j, filter)).map((j) => (
                  <article key={j.job_id} className="row">
                    <div className="row-main">
                      <div className="meta"><span className="who"><CompanyMark company={{ company_id: slugOf(j.company), name: j.company }} name={j.company} /><strong><Go to={`/startups/${j.job_id}`}>{j.company}</Go></strong></span><Tag tone={statusTone(j)}>{statusText(j)}</Tag>{reminders.includes(j.job_id) && <Tag tone="red">reminder</Tag>}</div>
                      <p className="muted">Started {runLabel(j.created_at.replace(/[-:]/g, "").replace(/Z$/, "Z"))}{j.focus ? ` · focus: ${j.focus}` : ""}{WAITING[j.status] ? ` · ${WAITING[j.status]} · ${waitText(hoursWaiting(j))}` : ""}{j.notices?.length ? ` · ${j.notices.length} notice(s)` : ""}</p>
                      {j.status === "FAILED" && j.error && <p className="muted">{j.error}</p>}
                    </div>
                    <Go className="btn btn-outline" to={`/startups/${j.job_id}`}>{WAITING[j.status] ? "Review" : "Open"}</Go>
                  </article>
                ))}
              </div>
            </>
          )}
        </Async>
      </Section>
    </>
  );
}
