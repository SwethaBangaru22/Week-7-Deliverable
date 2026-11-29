import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Cache Components off: every dashboard view is per-recruiter and per-org,
  // so there is little static shell to prerender, and leaving it on would force
  // a <Suspense> boundary around every auth() read.
  cacheComponents: false,
  // PGlite ships a wasm Postgres + extension tarballs; load them from
  // node_modules at runtime instead of bundling.
  serverExternalPackages: ["@electric-sql/pglite", "@electric-sql/pglite-pgvector"],
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
