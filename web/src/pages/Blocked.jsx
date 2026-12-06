import { useMemo, useState } from "react";
import { useScout } from "../App.jsx";
import { api } from "../api.js";
import { shortDate, useAsync } from "../lib.js";
import { Async, Badge, Empty, ErrorBanner, PageHead, SourceLink, StatTile } from "../components/ui.jsx";

const GRADES = {
  official: ["primary", "Official filing"],
  read: ["success", "Read from another website"],
  headline_only: ["warning", "Headline only"],
};

const WHY_NOT_READ = {
  robots: "robots.txt says no",
  forbids_automation: "its terms forbid automation",
  no_terms_page: "no terms page found",
  social_media: "social media",
  error: "error reading page",
};

const REVIEW_CHOICES = [
  ["correct", "Correct", "approved"],
  ["wrong", "Wrong", "denied"],
  ["unsure", "Unsure", "none"],
];

function StoryCard({ story, factsByItem, busyId, onReview }) {
  const [gradeTone, gradeLabel] = GRADES[story.grade] || ["neutral", story.grade || "Coverage"];
  const review = story.review || { status: "waiting", by: null, at: null };
  const readable = (story.gathered_from || []).filter((g) => g.read);
  const notRead = (story.gathered_from || []).filter((g) => !g.read);
  const resolvedFacts = (story.item_ids || [])
    .map((id) => factsByItem?.[id])
    .filter((item) => item && (item.key_facts?.length > 0));

  return (
    <article className="panel-row">
      <div className="row-body">
        <div className="badges">
          <Badge tone={gradeTone}>{gradeLabel}</Badge>
          {review.status === "correct" && (
            <Badge tone="success">checked by {review.by || "reviewer"}</Badge>
          )}
          {review.status === "wrong" && (
            <Badge tone="danger">Marked wrong{review.by ? ` by ${review.by}` : ""}</Badge>
          )}
          {review.status === "unsure" && (
            <Badge tone="warning">Marked unsure{review.by ? ` by ${review.by}` : ""}</Badge>
          )}
          {(!review.status || review.status === "waiting") && (
            <Badge tone="neutral">Waiting for review</Badge>
          )}
        </div>

        <div className="row-title">{story.headline}</div>

        {resolvedFacts.length > 0 && (
          <ul className="row-facts">
            {resolvedFacts.flatMap((item) => item.key_facts.slice(0, 2).map((fact, idx) => (
              <li key={`${item.id}-${idx}`}>{fact}</li>
            )))}
          </ul>
        )}

        {readable.length > 0 && (
          <div className="small">
            <strong>Information gathered from:</strong>{" "}
            {readable.map((g, idx) => (
              <span key={`${g.url}-${idx}`}>
                {idx > 0 ? ", " : ""}
                <SourceLink url={g.url}>{g.name || g.domain}</SourceLink>
              </span>
            ))}
          </div>
        )}

        {notRead.length > 0 && (
          <div className="small muted">
            <strong>Not read:</strong>{" "}
            {notRead.map((g, idx) => (
              <span key={`${g.domain}-${idx}`}>
                {idx > 0 ? "; " : ""}
                <span>{g.name || g.domain}</span> ({WHY_NOT_READ[g.why_not_read] || g.why_not_read || "not allowed"})
              </span>
            ))}
          </div>
        )}

        {(story.also_reported_by?.length > 0 || story.independent_sites > 0) && (
          <div className="row-meta">
            {story.also_reported_by?.length > 0 && (
              <span>Also reported by: {story.also_reported_by.join(", ")}</span>
            )}
            {story.also_reported_by?.length > 0 && story.independent_sites > 0 && (
              <span className="sep" aria-hidden>·</span>
            )}
            {story.independent_sites > 0 && (
              <span>{story.independent_sites} independent {story.independent_sites === 1 ? "site" : "sites"}</span>
            )}
          </div>
        )}
      </div>

      <div className="row-side">
        <div className="seg" role="group" aria-label={`Review ${story.headline}`}>
          {REVIEW_CHOICES.map(([status, label, cls]) => (
            <button
              key={status}
              type="button"
              className={`${review.status === status ? "on" : ""} ${cls}`}
              aria-pressed={review.status === status}
              disabled={busyId === story.story_id}
              onClick={() => onReview(story.story_id, status)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
    </article>
  );
}

export default function Blocked() {
  const { runId } = useScout();
  const state = useAsync(() => api.blocked(runId), [runId]);
  const [name, setName] = useState(() => {
    try { return localStorage.getItem("scout-name") || ""; } catch { return ""; }
  });
  const [showWrong, setShowWrong] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [message, setMessage] = useState(null);

  const summary = useMemo(() => {
    const companies = state.data?.companies || [];
    const stories = companies.flatMap((c) => c.stories || []);
    return {
      companies: companies.length,
      stories: stories.length,
      correct: stories.filter((s) => s.review?.status === "correct").length,
      wrong: stories.filter((s) => s.review?.status === "wrong").length,
      waiting: stories.filter((s) => !s.review?.status || s.review?.status === "waiting").length,
    };
  }, [state.data]);

  const submitReview = async (storyId, status) => {
    const trimmed = name.trim();
    if (!trimmed) {
      setMessage({ error: new Error("Enter your name first, so the team knows who reviewed this story.") });
      return;
    }
    try { localStorage.setItem("scout-name", trimmed); } catch { /* ignore storage restrictions */ }
    setBusyId(storyId);
    setMessage(null);
    try {
      await api.reviewBlocked(storyId, status, trimmed);
      setMessage({ ok: `Saved review (${status}) for story ${storyId}.` });
      state.reload();
    } catch (error) {
      setMessage({ error });
    }
    setBusyId(null);
  };

  return (
    <>
      <PageHead kicker="Review" title="Blocked websites">
        Coverage gathered from official filings and other websites when a company's own website refuses automated reading.
        Blocked links are never opened.
      </PageHead>

      {message?.error && <ErrorBanner error={message.error} />}
      {message?.ok && <div className="banner ok">{message.ok}</div>}

      <Async state={state} loading="Loading blocked-website reports...">
        {(data) => {
          const companies = data?.companies || [];
          const factsByItem = data?.facts_by_item || {};

          if (companies.length === 0) {
            return (
              <Empty>
                No blocked-website coverage is stored for {data?.run_id ? `run ${data.run_id}` : "any run"} yet.
              </Empty>
            );
          }

          return (
            <>
              <div className="stat-grid">
                <StatTile label="Blocked companies" value={summary.companies} />
                <StatTile label="Stories gathered" value={summary.stories} />
                <StatTile label="Confirmed correct" value={summary.correct} />
                <StatTile label="Waiting review" value={summary.waiting} note={`${summary.wrong} marked wrong`} />
              </div>

              <div className="toolbar-split">
                <label className="field small" style={{ minWidth: 240 }}>
                  <span>Your name</span>
                  <input
                    className="input"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="For example Parth"
                  />
                </label>

                <button
                  type="button"
                  className={`chip ${showWrong ? "on" : ""}`}
                  aria-pressed={showWrong}
                  onClick={() => setShowWrong((v) => !v)}
                >
                  {showWrong ? "Hide" : "Show"} wrong stories ({summary.wrong})
                </button>
              </div>

              {companies.map((report) => {
                const allStories = report.stories || [];
                const visibleStories = showWrong
                  ? allStories
                  : allStories.filter((s) => s.review?.status !== "wrong");
                const hiddenWrongCount = allStories.length - visibleStories.length;

                return (
                  <section key={report.company_id} className="stack">
                    <div className="card">
                      <div className="row-between">
                        <div>
                          <h3>{report.company}</h3>
                          <p className="small">
                            <strong>{report.company}'s website blocked us:</strong>{" "}
                            <span className="mono">{report.original_url || report.blocked_source_id}</span>{" "}
                            <Badge tone="danger">not opened</Badge>
                          </p>
                          <div className="row-meta" style={{ marginTop: 6 }}>
                            <span>Group {report.blocked_group}</span>
                            <span className="sep" aria-hidden>·</span>
                            <span>Searched: {shortDate(report.searched_at) || report.searched_at}</span>
                            <span className="sep" aria-hidden>·</span>
                            <span>Credits used: {report.credits_used ?? 0}</span>
                          </div>
                        </div>
                        <div className="badges">
                          <Badge tone="neutral">{allStories.length} {allStories.length === 1 ? "story" : "stories"}</Badge>
                        </div>
                      </div>
                      {report.notes?.length > 0 && (
                        <p className="detail-text">{report.notes.join(" ")}</p>
                      )}
                    </div>

                    {allStories.length === 0 ? (
                      <Empty>
                        No coverage found for this company. The search returned nothing we may read.
                      </Empty>
                    ) : visibleStories.length === 0 ? (
                      <Empty>
                        All {hiddenWrongCount} {hiddenWrongCount === 1 ? "story is" : "stories are"} currently marked wrong and hidden.
                      </Empty>
                    ) : (
                      <div className="panel">
                        {visibleStories.map((story) => (
                          <StoryCard
                            key={story.story_id}
                            story={story}
                            factsByItem={factsByItem}
                            busyId={busyId}
                            onReview={submitReview}
                          />
                        ))}
                      </div>
                    )}
                  </section>
                );
              })}
            </>
          );
        }}
      </Async>
    </>
  );
}
