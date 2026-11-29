import { sql } from "drizzle-orm";
import { getDb } from "@/lib/db";

// Public liveness/readiness probe: reports DB and parser reachability, no data.
export async function GET() {
  const checks: Record<string, "ok" | "down" | "unconfigured"> = {};

  try {
    const db = await getDb();
    await db.execute(sql`select 1`);
    checks.database = "ok";
  } catch {
    checks.database = "down";
  }

  const parserUrl = process.env.PARSER_URL;
  if (!parserUrl) {
    checks.parser = "unconfigured";
  } else {
    try {
      const res = await fetch(`${parserUrl}/health`, { signal: AbortSignal.timeout(3000) });
      checks.parser = res.ok ? "ok" : "down";
    } catch {
      checks.parser = "down";
    }
  }

  const healthy = checks.database === "ok";
  return Response.json(
    { status: healthy ? "ok" : "degraded", checks },
    { status: healthy ? 200 : 503, headers: { "cache-control": "no-store" } },
  );
}
