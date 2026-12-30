import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// `just web` serves the page while you work on it, and hands what it asks of the API to `just run`.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
