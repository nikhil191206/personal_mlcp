import { useCallback, useEffect, useState } from "react";

const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
export const nice = (v) => (v || "").replaceAll("_", " ");
export const isClientItem = (i) => (i.company || "").toLowerCase().startsWith("atlas copco");
export const safeUrl = (u) => (/^https?:\/\//i.test(u || "") ? u : null);
export const byNewest = (a, b) => (b.published_at || "").localeCompare(a.published_at || "");

export function shortDate(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || "");
  return m ? `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]} ${m[1]}` : "Date not stated";
}
export function runLabel(id) {
  const m = /^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})/.exec(id || "");
  return m ? `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]} ${m[1]}, ${m[4]}:${m[5]}` : id || "";
}
export function haystack(i) {
  return [i.title, i.company, i.product, i.technology, i.event_type, i.source_name, i.region, ...(i.key_facts || [])]
    .filter(Boolean).join(" ").toLowerCase().replaceAll("_", " ");
}
export const distinct = (items, key) => [...new Set(items.map((i) => i[key]).filter(Boolean))].sort();

export function download(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement("a"), { href: url, download: filename });
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Loads async data; `reload()` fetches again. */
export function useAsync(fn, deps) {
  const [state, setState] = useState({ loading: true, data: null, error: null });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    setState((s) => ({ ...s, loading: true, error: null }));
    fn().then((data) => alive && setState({ loading: false, data, error: null }))
        .catch((error) => alive && setState({ loading: false, data: null, error }));
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  return { ...state, reload: useCallback(() => setTick((t) => t + 1), []) };
}
