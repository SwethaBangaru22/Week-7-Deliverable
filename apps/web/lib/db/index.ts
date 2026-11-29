import path from "node:path";
import type { PgDatabase, PgQueryResultHKT } from "drizzle-orm/pg-core";
import * as schema from "./schema";

export type DB = PgDatabase<PgQueryResultHKT, typeof schema>;

export const MIGRATIONS_FOLDER = path.join(process.cwd(), "drizzle");

/**
 * Driver selection (no code changes between environments):
 *   DATABASE_URL on *.neon.tech  -> Neon serverless driver (Vercel / production)
 *   any other DATABASE_URL       -> node-postgres (docker-compose, CI)
 *   DATABASE_URL unset           -> embedded PGlite + pgvector at PGLITE_DIR
 *                                   (default ./.pglite), auto-migrated on first use
 */
export async function createDb(databaseUrl = process.env.DATABASE_URL): Promise<DB> {
  if (databaseUrl && /\.neon\.tech/.test(databaseUrl)) {
    const { drizzle } = await import("drizzle-orm/neon-serverless");
    return drizzle({ connection: databaseUrl, schema }) as unknown as DB;
  }

  if (databaseUrl) {
    const { drizzle } = await import("drizzle-orm/node-postgres");
    return drizzle({ connection: databaseUrl, schema }) as unknown as DB;
  }

  return createPgliteDb(process.env.PGLITE_DIR ?? path.join(process.cwd(), ".pglite"));
}

/** Embedded Postgres for local dev and tests. Pass "memory://" for a throwaway DB. */
export async function createPgliteDb(dataDir: string): Promise<DB> {
  const [{ PGlite }, { vector }, { drizzle }, { migrate }] = await Promise.all([
    import("@electric-sql/pglite"),
    import("@electric-sql/pglite-pgvector"),
    import("drizzle-orm/pglite"),
    import("drizzle-orm/pglite/migrator"),
  ]);
  const client = new PGlite({ dataDir, extensions: { vector } });
  const db = drizzle({ client, schema });
  await migrate(db, { migrationsFolder: MIGRATIONS_FOLDER });
  return db as unknown as DB;
}

// One instance per server process; survives Next.js dev hot reloads.
const globalForDb = globalThis as unknown as { __recruitingSwarmDb?: Promise<DB> };

export function getDb(): Promise<DB> {
  globalForDb.__recruitingSwarmDb ??= createDb().catch((err) => {
    globalForDb.__recruitingSwarmDb = undefined; // allow retry after a failed connect
    throw err;
  });
  return globalForDb.__recruitingSwarmDb;
}

export { schema };
