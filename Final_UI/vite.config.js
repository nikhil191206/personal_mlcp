import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The site talks to the team's Python API (started by `npm run dev`) through /api.
const API_PORT = process.env.SCOUT_API_PORT || "8790";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5180,
    host: "127.0.0.1",
    proxy: { "/api": { target: `http://127.0.0.1:${API_PORT}`, changeOrigin: false } },
  },
});
