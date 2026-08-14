import path from "node:path";
import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";
import electron from "vite-plugin-electron/simple";

const projectRoot = path.dirname(fileURLToPath(import.meta.url));
const electronDir = path.join(projectRoot, "electron");

export default defineConfig({
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
  plugins: [
    react(),
    electron({
      main: {
        entry: path.join(electronDir, "main.ts"),
      },
      preload: {
        // Absolute path — required by vite-plugin-electron
        input: path.join(electronDir, "preload.ts"),
        vite: {
          build: {
            rollupOptions: {
              output: {
                // Preload must stay CommonJS for contextIsolation + no nodeIntegration.
                // With package.json "type" omitted (CommonJS package), the plugin emits preload.js.
                format: "cjs",
                inlineDynamicImports: true,
                entryFileNames: "[name].js",
                chunkFileNames: "[name].js",
              },
            },
          },
        },
      },
      renderer: {},
    }),
  ],
  resolve: {
    alias: {
      "@": path.resolve(projectRoot, "src"),
    },
  },
  server: {
    port: 5173,
    strictPort: true,
  },
});
