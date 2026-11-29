import { defineConfig } from "drizzle-kit";

// `db:generate` only needs the schema. `db:migrate` targets DATABASE_URL
// (Neon or any Postgres). Local PGlite databases migrate themselves on first
// use, see lib/db/index.ts.
export default defineConfig({
  dialect: "postgresql",
  schema: "./lib/db/schema.ts",
  out: "./drizzle",
  dbCredentials: { url: process.env.DATABASE_URL ?? "" },
  strict: true,
  verbose: true,
});
