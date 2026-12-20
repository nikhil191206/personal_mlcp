// Calls to the team's local API (through the /api proxy). The Databricks token never reaches the browser.
async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  } catch {
    throw new Error("The API is not answering. Is `npm run dev` still running?");
  }
  const type = res.headers.get("content-type") || "";
  if (!res.ok) {
    const body = type.includes("json") ? await res.json().catch(() => ({})) : {};
    throw new Error(body.error || `Request failed (${res.status})`);
  }
  return type.includes("json") ? res.json() : res;
}
// Reads are kept in memory and also in the browser, so a reload shows the last data straight away while the
// fresh copy is fetched in the background. If the fresh copy differs, the page quietly refreshes once.
// Any save (POST) or a finished rerun clears the cache so the next read is fresh.
const cache = new Map();
const KEY = "scout-cache:";
const listeners = new Set();
export const onFresh = (fn) => { listeners.add(fn); return () => listeners.delete(fn); };

const saved = (path) => { try { const t = localStorage.getItem(KEY + path); return t ? JSON.parse(t) : null; } catch { return null; } };
const save = (path, data) => { try { localStorage.setItem(KEY + path, JSON.stringify(data)); } catch { /* storage full: skip */ } };

const cached = (path) => {
  if (cache.has(path)) return cache.get(path);
  const old = saved(path);
  const fresh = request(path).then((data) => {
    if (old && JSON.stringify(old) !== JSON.stringify(data)) { cache.set(path, Promise.resolve(data)); listeners.forEach((f) => f()); }
    save(path, data);
    return data;
  }).catch((e) => { cache.delete(path); if (old) return old; throw e; });
  const p = old ? Promise.resolve(old) : fresh;
  if (old) fresh.catch(() => {});
  cache.set(path, p);
  return p;
};
const wipe = () => {
  cache.clear();
  try { Object.keys(localStorage).filter((k) => k.startsWith(KEY)).forEach((k) => localStorage.removeItem(k)); } catch { /* ignore */ }
};
const post = (path, body) => { wipe(); return request(path, { method: "POST", body: JSON.stringify(body ?? {}) }); };

export const clearCache = wipe;

// Only the blocked-website copies are dropped after a review, so the other pages stay fast.
const dropBlocked = () => {
  for (const k of [...cache.keys()]) if (k.startsWith("/api/blocked")) cache.delete(k);
  try { Object.keys(localStorage).filter((k) => k.startsWith(KEY + "/api/blocked")).forEach((k) => localStorage.removeItem(k)); } catch { /* ignore */ }
};

export const api = {
  runs: () => cached("/api/runs"),
  run: (id) => cached(`/api/runs/${id}`),
  facts: () => cached("/api/facts"),
  saveFacts: (decisions) => post("/api/facts", { decisions }),
  sources: () => cached("/api/sources"),
  setSource: (id, value) => post("/api/sources", { id, value }),
  rerun: () => request("/api/rerun"),
  // The scout's filters (regions, how recent, technologies, types of news, words). Shown from the saved copy first, then
  // refreshed in the background. Saving clears the copy and starts a new update.
  settings: () => cached("/api/settings"),
  saveSettings: (body) => post("/api/settings", body),
  // Blocked websites (read from the saved copy first, like the other pages) and the reviewer's marks.
  blocked: (runId) => cached(runId ? `/api/blocked/${runId}` : "/api/blocked"),
  reviewBlocked: async (storyId, status, by) => { const r = await request("/api/blocked/review", { method: "POST", body: JSON.stringify({ story_id: storyId, status, by }) }); dropBlocked(); return r; },
  // Find more sources: never kept in the saved copy, because credits and progress change while you watch.
  searchCredits: () => request("/api/search/credits"),
  shortlist: () => request("/api/sources/shortlist"),
  findSources: () => post("/api/sources/find", { confirm: true }),
  addSource: (candidateId, by) => post("/api/sources/add", { candidate_id: candidateId, by }),
  report: async (runId, fmt) => (await post(`/api/reports/${runId}/${fmt}`)).blob(),
  companies: (runId) => cached(`/api/companies/${runId}`),
  companyReport: async (runId, id, fmt) => (await post(`/api/companies/${runId}/${id}/report/${fmt}`)).blob(),
  // Version 2: scout one startup. Never kept in the saved copy, because a job changes while you watch.
  startups: () => request("/api/v2/jobs"),
  startup: (id) => request(`/api/v2/jobs/${id}`),
  newStartup: (body) => request("/api/v2/jobs", { method: "POST", body: JSON.stringify(body) }),
  newStartups: (body) => request("/api/v2/jobs/batch", { method: "POST", body: JSON.stringify(body) }),
  decide: (id, body) => request(`/api/v2/jobs/${id}/decision`, { method: "POST", body: JSON.stringify(body) }),
  retryStartup: (id) => request(`/api/v2/jobs/${id}/retry`, { method: "POST", body: "{}" }),
  startupFile: async (id, fmt) => (await request(`/api/v2/jobs/${id}/report/${fmt}`, { method: "POST", body: "{}" })).blob(),
  sourceFamilies: () => request("/api/v2/registry"),
};
