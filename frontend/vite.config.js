import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
const routes = [
  "auth",
  "logout",
  "profile",
  "onboarding",
  "interests",
  "papers",
  "recommend",
  "search",
  "tags",
  "evaluation",
  "assistant",
  "conversations",
  "health",
];
export default defineConfig({
  plugins: [react()],
  build: { outDir: "../dist", emptyOutDir: true },
  server: {
    port: 5173,
    proxy: Object.fromEntries(
      routes.map((r) => ["/" + r, "http://127.0.0.1:8876"]),
    ),
  },
});
