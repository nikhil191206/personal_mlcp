// Small shared pieces, in the style of atlascopcogroup.com.
export function Hero({ kicker, title, children, big }) {
  return (
    <section className={`hero ${big ? "big" : ""}`}>
      <div className="wrap">
        {kicker && <p className="kicker">{kicker}</p>}
        <h1>{title}</h1>
        {children && <p className="lead">{children}</p>}
      </div>
    </section>
  );
}

export function Stats({ items }) {
  return (
    <section className="stats">
      <div className="wrap stats-grid">
        {items.map(([value, label, text, href]) => {
          const inner = (<><strong>{value}</strong><span className="stat-label">{label}</span>{text && <span className="stat-text">{text}</span>}{href && <span className="stat-go">View →</span>}</>);
          return href ? <a key={label} className="stat" href={href}>{inner}</a> : <div key={label} className="stat">{inner}</div>;
        })}
      </div>
    </section>
  );
}

export function Section({ title, children, aside }) {
  return (
    <section className="section">
      <div className="wrap">
        {(title || aside) && <div className="section-head">{title && <h2>{title}</h2>}{aside}</div>}
        {children}
      </div>
    </section>
  );
}

/** Shows loading and error states, then calls children(data). */
export function Async({ state, children }) {
  if (state.error) return <div className="banner error">{state.error.message}</div>;
  if (state.loading && !state.data) return <p className="muted">Loading…</p>;
  return children(state.data);
}

export const Link = ({ href, children }) =>
  href ? <a className="arrow-link" href={href} target="_blank" rel="noopener noreferrer">{children}</a> : <span>{children}</span>;

export const Tag = ({ children, tone }) => <span className={`tag ${tone || ""}`}>{children}</span>;

/** The three gold link tiles of atlascopcogroup.com: small label, serif title, one line. */
export function Tiles({ items }) {
  return (
    <div className="tiles-wrap">
      <div className="wrap tiles">
        {items.map(([to, label, title, text]) => (
          <a key={to} className="tile" href={to}><span className="eyebrow">{label}</span><strong>{title}</strong><span>{text}</span></a>
        ))}
      </div>
    </div>
  );
}
