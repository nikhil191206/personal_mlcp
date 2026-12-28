import { safeUrl } from "./lib.js";

// Every file in src/logos/ is bundled with the site: no guessing file names, no failed requests,
// and the browser keeps them cached. Name a file after the company id, e.g. fluke.svg.
const files = import.meta.glob("./logos/*.{png,svg,jpg,webp}", { eager: true, query: "?url", import: "default" });
const local = {};
for (const [path, url] of Object.entries(files)) local[path.split("/").pop().replace(/\.[^.]+$/, "")] = url;

export const ownLogo = (id) => local[id] || null;
export const slugOf = (t) => (t || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

/** One address for a company's logo: the bundled file if there is one, else the one read from its website. */
export const logoSrc = (company) => (company ? ownLogo(company.company_id) || safeUrl(company.logo?.url) : null);

// Remember which logos are wide, so a card never changes shape after it has been shown once.
const shapes = new Map();
export const isWide = (src) => shapes.get(src);
export const rememberShape = (src, img) => shapes.set(src, img.naturalWidth / Math.max(img.naturalHeight, 1) > 1.35);

// Load every bundled logo as soon as the site opens, so they are ready before the first card is drawn.
for (const url of Object.values(local)) {
  const img = new Image();
  img.onload = () => rememberShape(url, img);
  img.src = url;
}
