import { resolve } from "node:path";
import preact from "@preact/preset-vite";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

// Two builds from one codebase:
//   vite build                -> dist/app     the app the backend serves (connect, review, story)
//   vite build --mode report  -> dist/report  one offline index.html; the backend injects the data
export default defineConfig(({ mode }) => {
  const report = mode === "report";
  return {
    plugins: [preact(), tailwindcss(), ...(report ? [viteSingleFile({ removeViteModuleLoader: true })] : [])],
    server: {
      port: 5317,
      // The local backend (`sovittu review`) listens on 7337. Calls to /api go there in development.
      proxy: { "/api": "http://127.0.0.1:7337" },
    },
    build: report
      ? {
          outDir: "dist/report",
          emptyOutDir: true,
          assetsInlineLimit: () => true,
          rolldownOptions: { input: resolve(import.meta.dirname, "report.html") },
        }
      : { outDir: "dist/app", emptyOutDir: true },
    test: { environment: "node" },
  };
});
