import { Hero, Section } from "../ui.jsx";

// Text only. One step at a time, in the style of the "The Group in 2025" block on atlascopcogroup.com:
// a large number, a short heading and one clear sentence.
const STEPS = [
  ["It scouts for a company", "The scout looks for news about each competitor on an approved list of websites, and groups every fact under the company it is about."],
  ["It reads only what it is allowed to", "Before reading a website it checks robots.txt and the terms of use, and waits a few seconds between pages. If a site says no, the scout stops."],
  ["It keeps short facts, not articles", "From each page it keeps the headline, the date and the sentences that state something concrete. Personal names are removed, and company contacts are shared mailboxes only."],
  ["Blocked websites have their own section", "Some companies do not let robots read their website. We never open it. We show what official filings and other allowed websites say, and a person marks each story Correct, Wrong or Unsure."],
  ["It finds new websites with a licensed search", "We compared DuckDuckGo, an agentic scraper and Firecrawl. Firecrawl returns only links, and every link is checked by our own rules before anything is read."],
  ["Every company gets a report", "Each company has a one-page report with its logo, as PDF or PowerPoint. The Reports page holds the full brief."],
];

export default function HowItWorks() {
  return (
    <>
      <Hero kicker="About this tool" title="How it works">The Market &amp; Technology Scout, step by step.</Hero>
      <Section>
        <ol className="steps">
          {STEPS.map(([title, text], i) => (
            <li key={title} className="step">
              <span className="step-no">{i + 1}</span>
              <div><h3>{title}</h3><p>{text}</p></div>
            </li>
          ))}
        </ol>
        <p className="steps-note">Some facts may be missing or wrong, because web pages are written in many ways. A person should check a fact before it is used in a decision.</p>
      </Section>
    </>
  );
}
