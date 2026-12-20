// Shared helpers for the Version 2 pages (scout one startup).
export const WORKING = ["QUEUED", "RUNNING"];
export const WAITING = { AWAITING_CP1: "CP1", AWAITING_CP2: "CP2", AWAITING_CP3: "CP3", AWAITING_APPROVAL: "CP4" };
export const CP_TITLE = {
  CP1: "Approve the research plan", CP2: "Approve the data and sources", CP3: "Check the citations and findings", CP4: "Final approval",
};
export const STEP_NAME = { plan: "Planning", research: "Researching", assess: "Assessing and reviewing", report: "Building the report" };

export function statusText(job) {
  const cp = WAITING[job.status];
  if (cp) return `Waiting for you: ${CP_TITLE[cp].toLowerCase()} (${cp})`;
  if (job.status === "DONE") return "Done";
  if (job.status === "FAILED") return "Stopped with a problem";
  return `${STEP_NAME[job.step] || "Starting"}…`;
}
export const statusTone = (job) => (job.status === "DONE" ? "green" : job.status === "FAILED" ? "red" : WAITING[job.status] ? "sand" : "");

// The six blocks of the Atlas Copco template, with the field names the backend uses.
export const BLOCKS = [
  ["Business description and ownership", ["location", "founded", "company_type", "ceo", "employees", "revenue", "investment", "investment_phase", "investors", "products_in_operation", "looking_for", "patent_count", "ip_people"]],
  ["Products, markets and finances", ["main_product", "other_products", "target_market", "customers", "product_cost", "running_cost", "production_capacity"]],
  ["Technology, product, service", ["operating_principle", "efficiency", "materials", "operating_conditions", "lifetime", "maintenance"]],
  ["Technology assessment by Atlas Copco", ["advantages", "competitive_advantage", "business_model", "business_conditions", "competitors", "disadvantages", "weakness_fixable", "maturity"]],
  ["Value for Atlas Copco", ["collaboration_view", "collaboration_point", "threat_or_opportunity", "ac_products_fit"]],
  ["Links and attachments", ["website", "contact", "attachments"]],
];
export const label = (f) => f.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());

/** The name saved in this browser, used as the person who decided. */
export const getBy = () => { try { return localStorage.getItem("scout-by") || ""; } catch { return ""; } };
export const setBy = (v) => { try { localStorage.setItem("scout-by", v); } catch { /* ignore */ } };

/** Hours a job has been waiting since its last change (0 when unknown). */
export const hoursWaiting = (job) => { const t = Date.parse(job.updated_at || ""); return Number.isNaN(t) ? 0 : Math.max(0, (Date.now() - t) / 3600000); };
export const waitText = (h) => (h < 1 ? "waiting less than 1 h" : h < 48 ? `waiting ${Math.floor(h)} h` : `waiting ${Math.floor(h / 24)} days`);
/** The website part of an address, for "this blocks every page on …". */
export const siteName = (url) => { try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return url || ""; } };
export const FILTERS = [["all", "All"], ["waiting", "Waiting for me"], ["running", "Running"], ["done", "Done"], ["failed", "Stopped"]];
export const matchFilter = (job, f) => f === "all" || (f === "waiting" && !!WAITING[job.status]) || (f === "running" && WORKING.includes(job.status)) || (f === "done" && job.status === "DONE") || (f === "failed" && job.status === "FAILED");
