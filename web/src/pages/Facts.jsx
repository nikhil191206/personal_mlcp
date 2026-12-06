import { useEffect, useMemo, useState } from "react";
import { useScout } from "../App.jsx";
import { api } from "../api.js";
import { byNewest, isClientItem, nice, shortDate, useAsync } from "../lib.js";
import { Async, Badge, Empty, ErrorBanner, PageHead, SourceLink, StatTile } from "../components/ui.jsx";

const CHOICES = [["approved", "Important"], ["denied", "Not important"], ["", "Not decided"]];
const SHOWN = 80;

const HARD_RULE_REASONS = {
  question: "Hard rule: a question",
  how_to_advice: "Hard rule: advice to the reader",
  advertising: "Hard rule: promotional language",
  vague_reference: "Hard rule: vague opening or missing name",
  cut_off: "Hard rule: incomplete sentence or removed name",
  page_text: "Hard rule: website navigation or boilerplate",
};

const MODEL_REASONS = {
  low_score: "Model score below threshold",
  off_topic: "Model: off-topic",
  no_detail: "Model: no concrete detail",
};

function formatReasons(reasons = []) {
  if (!reasons.length) return "Model score below threshold";
  return reasons.map((code) => HARD_RULE_REASONS[code] || MODEL_REASONS[code] || nice(code)).join("; ");
}

function ScoreBar({ score, threshold }) {
  if (score == null || Number.isNaN(Number(score))) {
    return <span className="small muted">Score unavailable</span>;
  }
  const value = Math.max(0, Math.min(1, Number(score)));
  const pct = Math.round(value * 100);
  const cutoff = threshold != null ? Number(threshold) : 0.5;
  const color = value >= cutoff ? "var(--color-success)" : "var(--color-warning)";
  return (
    <div className="score">
      <span>Score <strong>{value.toFixed(2)}</strong></span>
      <div className="track" aria-hidden><div style={{ width: `${pct}%`, background: color }} /></div>
      {threshold != null && <span className="muted">(threshold {Number(threshold).toFixed(2)})</span>}
    </div>
  );
}

export default function Facts() {
  const { envelope, pollRerun } = useScout();
  const saved = useAsync(() => api.facts(), []);
  const [changes, setChanges] = useState({});
  const [view, setView] = useState("all");
  const [showRejected, setShowRejected] = useState(false);
  const [status, setStatus] = useState(null);

  useEffect(() => setChanges({}), [saved.data]);

  return (
    <>
      <PageHead kicker="Review" title="Facts">
        Mark each fact Important or Not important. Not important facts are left out of the next run and of the report.
      </PageHead>
      <Async state={saved} loading="Loading your decisions...">
        {(d) => (
          <Async state={envelope} loading="Loading facts...">
            {(env) => (
              <FactList
                env={env}
                brain={d.brain || null}
                decisions={{ ...d.decisions, ...changes }}
                changes={changes}
                setChanges={setChanges}
                view={view}
                setView={setView}
                showRejected={showRejected}
                setShowRejected={setShowRejected}
                status={status}
                onSave={async () => {
                  setStatus({ saving: true });
                  try {
                    const r = await api.saveFacts(changes);
                    setStatus({ ok: r.queued ? "Saved. A run is already going; a new one starts right after it." : "Saved. A new run is starting." });
                    saved.reload();
                    pollRerun();
                  } catch (error) { setStatus({ error }); }
                }}
              />
            )}
          </Async>
        )}
      </Async>
    </>
  );
}

function FactList({
  env,
  brain,
  decisions,
  changes,
  setChanges,
  view,
  setView,
  showRejected,
  setShowRejected,
  status,
  onSave,
}) {
  const items = useMemo(() => (env ? env.items.filter((i) => !isClientItem(i) && i.key_facts?.length).sort(byNewest) : []), [env]);
  if (!env) return <Empty>No facts yet.</Empty>;

  const count = (k) => items.filter((i) => (decisions[i.id] || "") === k).length;
  const visible = items.filter((i) => view === "all" || (decisions[i.id] || "") === view).slice(0, SHOWN);
  const nChanges = Object.keys(changes).length;
  const hasModelItems = items.some((i) => Boolean(i.fact_model));
  const provenanceValid = brain?.provenance_valid === true;
  const evaluationStatus = brain?.evaluation_status || "pending";
  const canShowScores = hasModelItems && provenanceValid;

  return (
    <>
      {brain && (!provenanceValid || evaluationStatus !== "passed") && (hasModelItems || brain.weights_present) && (
        <div className={`banner ${evaluationStatus === "failed" ? "warn" : "info"}`} role="status">
          {brain.status_message}
        </div>
      )}

      <div className="stat-grid">
        <StatTile label="Important" value={count("approved")} />
        <StatTile label="Not important" value={count("denied")} />
        <StatTile label="Not decided" value={count("")} />
      </div>

      <div className="toolbar-split">
        <div className="chips" role="group" aria-label="Show">
          {[["all", "All"], ["", "Not decided"], ["approved", "Important"], ["denied", "Not important"]].map(([k, l]) => (
            <button key={k || "none"} className={`chip ${view === k ? "on" : ""}`} aria-pressed={view === k} onClick={() => setView(k)}>{l}</button>
          ))}
        </div>

        {canShowScores && (
          <button
            type="button"
            className={`chip ${showRejected ? "on" : ""}`}
            aria-pressed={showRejected}
            onClick={() => setShowRejected((v) => !v)}
          >
            Show rejected candidates
          </button>
        )}
      </div>

      {status?.error && <ErrorBanner error={status.error} />}
      {status?.ok && <div className="banner ok">{status.ok}</div>}
      <div className="panel">
        {visible.length === 0 && <div className="panel-row"><span className="muted">Nothing in this view.</span></div>}
        {visible.map((item) => {
          const current = decisions[item.id] || "";
          const candidates = item.fact_candidates || [];
          const hasBrainModel = Boolean(item.fact_model);
          const primaryCandidate = candidates.find((c) => c.kept && c.text === item.key_facts[0])
            || candidates.find((c) => c.kept);
          const rejected = candidates.filter((c) => !c.kept);

          return (
            <article key={item.id} className="panel-row">
              <div className="row-body">
                <div className="row-meta">
                  <strong>{item.company || "Unknown company"}</strong>
                  <span className="sep" aria-hidden>·</span><span>{nice(item.event_type) || "other"}</span>
                  <span className="sep" aria-hidden>·</span><span>{shortDate(item.published_at) || "Date not stated"}</span>
                  {hasBrainModel && provenanceValid && (
                    <Badge tone="primary">selected by a scoring model</Badge>
                  )}
                  {hasBrainModel && !provenanceValid && (
                    <Badge tone="warning">synthetic/unverified preview · scores withheld</Badge>
                  )}
                </div>

                <p className="row-text">{item.key_facts[0]}</p>

                {hasBrainModel && provenanceValid && (
                  <ScoreBar score={primaryCandidate?.score} threshold={brain?.threshold} />
                )}

                {hasBrainModel && provenanceValid && showRejected && (
                  <div className="detail-text">
                    {rejected.length === 0 ? (
                      <span className="muted">No rejected candidates for this article.</span>
                    ) : (
                      <>
                        <strong>Rejected candidates ({rejected.length}):</strong>
                        <ul className="row-facts">
                          {rejected.map((c, idx) => (
                            <li key={`${item.id}-rej-${idx}`}>
                              <span>{c.text}</span>{" "}
                              <span className="muted">
                                — {c.score != null ? `score ${Number(c.score).toFixed(2)}` : "score n/a"} · {formatReasons(c.reasons)}
                              </span>
                            </li>
                          ))}
                        </ul>
                      </>
                    )}
                  </div>
                )}

                <div><SourceLink url={item.source_url}>{item.source_name}</SourceLink></div>
              </div>
              <div className="row-side">
                <div className="seg" role="radiogroup" aria-label="Decision">
                  {CHOICES.map(([value, label]) => (
                    <button key={label} role="radio" aria-checked={current === value}
                            className={`${current === value ? "on" : ""} ${value || "none"}`}
                            onClick={() => setChanges((c) => ({ ...c, [item.id]: value }))}>{label}</button>
                  ))}
                </div>
              </div>
            </article>
          );
        })}
      </div>
      {items.length > SHOWN && <p className="note">Showing the {SHOWN} newest facts in this view.</p>}
      <div className="savebar">
        <span className="small">{nChanges ? `${nChanges} unsaved change${nChanges === 1 ? "" : "s"}` : "No unsaved changes"}</span>
        <button className="btn btn-accent" disabled={!nChanges || status?.saving} onClick={onSave}>
          {status?.saving ? "Saving..." : "Save and rerun"}
        </button>
      </div>
    </>
  );
}
