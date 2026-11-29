import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@": import.meta.dirname } },
  test: {
    environment: "node",
    include: ["tests/**/*.test.ts"],
    testTimeout: 60_000, // first PGlite boot unpacks the wasm + pgvector bundle
    hookTimeout: 60_000,
  },
});
