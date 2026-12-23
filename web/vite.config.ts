import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: { port: 5173 },
  preview: { port: 4173 },
  // One bundle (~160 KB gzipped, mostly React + Leaflet) is fine for this app.
  build: { chunkSizeWarningLimit: 700 },
});
