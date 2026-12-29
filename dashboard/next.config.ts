import type { NextConfig } from "next";
import { PHASE_DEVELOPMENT_SERVER } from "next/constants";

// The addresses of the Python API (api/main.py).
const API = ["health", "model", "channels", "behaviour", "response-curves/:id", "current-plan", "plan", "plan/weekly", "simulate", "budget-curve", "history", "monitoring", "docs", "openapi.json"];

export default function config(phase: string): NextConfig {
  // npm run dev: the pages come from Next.js, and the numbers from the API on port 8000
  if (phase === PHASE_DEVELOPMENT_SERVER) {
    const to = process.env.API_DEV_URL ?? "http://127.0.0.1:8000";
    return { devIndicators: false, agentRules: false, experimental: { agentUpgrade: false }, rewrites: async () => API.map((p) => ({ source: `/${p}`, destination: `${to}/${p}` })) };
  }
  // npm run build: plain files in out/, which the Python API serves at the same address
  return { output: "export", trailingSlash: true };
}
