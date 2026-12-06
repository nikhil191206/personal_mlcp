import { useState } from "react";
import { useScout } from "../App.jsx";
import { api } from "../api.js";
import { download } from "../lib.js";
import { Async, Hero, Section } from "../ui.jsx";

const FORMATS = [["pptx", "PowerPoint", "Slides for the meeting: facts, sources and why it matters."], ["pdf", "PDF", "The same brief as a document to send or print."]];

export default function Report() {
  const { envelope, runId } = useScout();
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const build = async (fmt) => {
    setBusy(fmt); setError(null);
    try { download(await api.report(runId, fmt), `brief_${runId}.${fmt}`); } catch (e) { setError(e.message); }
    setBusy(null);
  };
  return (
    <>
      <Hero kicker="The brief" title="Report">One document with three parts: the facts, the sources, and why it matters for Atlas Copco. Facts marked Not important are left out.</Hero>
      <Async state={envelope}>
        {(env) => {
          if (!env) return <Section><p className="muted">No results yet.</p></Section>;
          return (
            <>
              <Section>
                {error && <div className="banner error">{error}</div>}
                <div className="cards two">
                  {FORMATS.map(([fmt, name, text]) => (
                    <article key={fmt} className="card">
                      <h3>{name}</h3><p>{text}</p>
                      <button className="btn" disabled={!!busy} onClick={() => build(fmt)}>{busy === fmt ? "Building…" : `Download ${name}`}</button>
                    </article>
                  ))}
                </div>
                <p className="muted">The file is created when you click the button and can take a few seconds. It includes only the facts you did not mark Not important.</p>
              </Section>
            </>
          );
        }}
      </Async>
    </>
  );
}
