import { useState } from "react";
import { isWide, logoSrc, ownLogo, rememberShape, slugOf } from "./logos.js";

/** The small company mark next to a name. Round for a square-ish logo, a small rectangle for a wide one, and a
 *  teal circle with the first letter when there is no logo. A file in src/logos/<company-id>.* is used first. */
export default function CompanyMark({ company, name }) {
  // the company's own record first; if it is missing (or has no logo), a bundled file named after the company
  const src = logoSrc(company) || ownLogo(slugOf(name || company?.name));
  const [failed, setFailed] = useState(false);
  const [wide, setWide] = useState(src ? isWide(src) : undefined);
  const label = name || company?.name || "";
  if (!src || failed) return <span className="mark initial" aria-hidden>{label.slice(0, 1)}</span>;

  const onDark = /white|light|inverse/i.test(src);   // a white logo needs a dark shape behind it
  return (
    <span className={`mark ${wide === undefined ? "pending" : wide ? "wide" : "round"} ${onDark ? "dark" : ""}`}>
      <img src={src} alt="" decoding="async" referrerPolicy="no-referrer"
           onLoad={(e) => { rememberShape(src, e.target); setWide(isWide(src)); }}
           onError={() => setFailed(true)} />
    </span>
  );
}
