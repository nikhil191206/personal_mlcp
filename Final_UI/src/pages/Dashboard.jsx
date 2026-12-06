import { useMemo } from "react";
import { Link as Go } from "react-router-dom";
import { useScout } from "../App.jsx";
import { api } from "../api.js";
import { byNewest, isClientItem, nice, safeUrl, shortDate, useAsync } from "../lib.js";
import { Async, Hero, Link, Section, Tag, Tiles } from "../ui.jsx";
import CompanyMark from "../CompanyMark.jsx";

/** Home: what happened, in a few numbers and the newest stories. The full list is on the News page. */
export default function Dashboard() {
  const { envelope, runId } = useScout();
  const companies = useAsync(() => (runId ? api.companies(runId) : Promise.resolve(null)), [runId]);
  return (
    <Async state={envelope}>
      {(env) => (env ? <Body env={env} companies={companies.data} /> : <Section><p className="muted">No runs yet.</p></Section>)}
    </Async>
  );
}

function Body({ env, companies }) {
  const items = useMemo(() => env.items.filter((i) => !isClientItem(i) && i.key_facts?.length).sort(byNewest), [env]);
  const list = (companies?.index.companies || []).filter((c) => !c.is_own_brand && c.item_ids.length);
  const byName = Object.fromEntries(list.map((c) => [c.name.toLowerCase(), c]));
  const top = items.slice(0, 5);

  return (
    <>
      <Hero big kicker="Atlas Copco · Compressor Technique" title="Market & Technology Scout">
        Public news about compressor companies, reduced to short facts you can check. Every fact links back to its source.
      </Hero>
      <Tiles items={[
        ["/news", "News", "Read the news", "Search the latest facts."],
        ["/companies", "Companies", "See each company", "Logo, contacts and a one-page report."],
        ["/report", "Reports", "Download the report", "PowerPoint or PDF."],
      ]} />
      <Section title="Latest stories" aside={<Go className="arrow-link" to="/news">See all news</Go>}>
        <div className="cards">
          {top.map((i) => (
            <article key={i.id} className="card">
              <div className="meta">
                <span className="who">{i.company && <CompanyMark company={byName[i.company.toLowerCase()]} name={i.company} />}<strong>{i.company || "Company not stated"}</strong></span>
                <span>{nice(i.event_type) || "other"}</span><span>{shortDate(i.published_at)}</span>
              </div>
              <h3>{i.title}</h3>
              <p>{i.key_facts[0]}</p>
              <div className="card-foot">
                <Tag tone={i.label === "fact" ? "green" : ""}>{i.label === "fact" ? "Independent fact" : "Company statement"}</Tag>
                <Link href={safeUrl(i.source_url)}>Read the source: {i.source_name}</Link>
              </div>
            </article>
          ))}
        </div>
        {top.length === 0 && <p className="muted">No stories yet.</p>}
      </Section>
      {list.length > 0 && (
        <Section title="Companies in the news" aside={<Go className="arrow-link" to="/companies">See all companies</Go>}>
          <div className="chips">
            {list.slice(0, 12).map((c) => (
              <Go key={c.company_id} className="chip" to="/companies"><span className="who"><CompanyMark company={c} name={c.name} />{c.name} ({c.item_ids.length})</span></Go>
            ))}
          </div>
        </Section>
      )}
    </>
  );
}
