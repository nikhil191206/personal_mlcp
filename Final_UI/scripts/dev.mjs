// `npm run dev`: starts the team's Python API (read-only use of the repo) and this site together. Ctrl+C stops both.
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = resolve(dirname(fileURLToPath(import.meta.url)), "..");
// The API is in the folder above (this repository), or in a personal_mlcp folder next to Final_UI.
const found = [resolve(here, ".."), resolve(here, "..", "personal_mlcp")].find((d) => existsSync(join(d, "web", "api", "server.py")));
const repo = process.env.ATLAS_REPO ? resolve(process.env.ATLAS_REPO) : found || resolve(here, "..");
const python = [join(repo, ".venv", "Scripts", "python.exe"), join(repo, ".venv", "bin", "python")].find(existsSync);
const server = join(repo, "web", "api", "server.py");

if (!existsSync(server)) {
  console.error(`The team's API was not found at ${server}. Set ATLAS_REPO to the folder that holds web/api/server.py.`);
  process.exit(1);
}
const port = process.env.SCOUT_API_PORT || "8790";
const env = { ...process.env, ATLAS_REPO: repo, SCOUT_API_PORT: port, PYTHONIOENCODING: "utf-8" };

const children = [];
const stopAll = () => { for (const c of children) if (!c.killed) c.kill(); process.exit(0); };
const start = (name, cmd, args) => {
  const child = spawn(cmd, args, { cwd: here, stdio: "inherit", env });
  child.on("exit", (code) => { if (code) console.error(`${name} stopped with exit code ${code}`); stopAll(); });
  children.push(child);
};
process.on("SIGINT", stopAll);
process.on("SIGTERM", stopAll);

start("API", python || "python", ["-u", server]);
start("Site", process.execPath, [join(here, "node_modules", "vite", "bin", "vite.js")]);
console.log("\n  Final UI: http://127.0.0.1:5180\n");
